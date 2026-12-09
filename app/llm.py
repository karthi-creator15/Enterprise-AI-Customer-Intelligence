import time
import requests
from datetime import datetime, timezone
from sqlalchemy import func
from app.config import settings
from app.db.database import SessionLocal
from app.db import models

USAGE = {'prompt_tokens': 0, 'completion_tokens': 0, 'estimated_cost_usd': 0.0, 'requests': 0, 'retries': 0}


def count_tokens(text):
    """Count with the assessment tokenizer; retain a safe fallback if it is unavailable."""
    try:
        import tiktoken
        return len(tiktoken.get_encoding('cl100k_base').encode(text or ''))
    except Exception:
        return max(0, len((text or '').split()))


def _month_spend(db):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    start = datetime(now.year, now.month, 1)
    return float(db.query(func.coalesce(func.sum(models.UsageRecord.estimated_cost_usd), 0.0)).filter(
        models.UsageRecord.created_at >= start,
        models.UsageRecord.status == 'success'
    ).scalar() or 0.0)


def _budget(db):
    row = db.get(models.BudgetSetting, 'default')
    return float(row.monthly_budget_usd if row else settings.monthly_budget_usd)


def _record_usage(prompt_tokens, completion_tokens, status='success', operation='generate'):
    cost = (prompt_tokens * settings.input_cost_per_1k_tokens_usd + completion_tokens * settings.output_cost_per_1k_tokens_usd) / 1000.0
    db = SessionLocal()
    try:
        db.add(models.UsageRecord(
            provider='ollama', model=settings.ollama_model, operation=operation,
            prompt_tokens=int(prompt_tokens), completion_tokens=int(completion_tokens),
            estimated_cost_usd=float(cost), status=status
        ))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()
    return cost


def _record_blocked(prompt_tokens, operation, reason):
    _record_usage(prompt_tokens, 0, status='blocked', operation=operation)
    db = SessionLocal()
    try:
        db.add(models.AuditLog(event='usage_limit_blocked', detail=str({
            'operation': operation, 'reason': reason, 'prompt_tokens': int(prompt_tokens),
            'max_run_tokens': int(settings.max_run_tokens),
            'max_run_cost_usd': float(settings.max_run_cost_usd),
        })))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def usage_snapshot():
    return dict(USAGE)


def ollama_generate(prompt, system='You are a careful enterprise assistant.', temperature=0.1, operation='generate'):
    prompt_tokens = count_tokens(prompt) + count_tokens(system)
    max_total_tokens = max(1, int(settings.max_run_tokens))
    if prompt_tokens >= max_total_tokens:
        _record_blocked(prompt_tokens, operation, 'per_run_token_cap')
        return ''

    max_completion_tokens = max_total_tokens - prompt_tokens
    estimated_run_cost = (
        prompt_tokens * settings.input_cost_per_1k_tokens_usd
        + max_completion_tokens * settings.output_cost_per_1k_tokens_usd
    ) / 1000.0

    db = SessionLocal()
    try:
        monthly_spend = _month_spend(db)
        monthly_budget = _budget(db)
    finally:
        db.close()

    if estimated_run_cost > float(settings.max_run_cost_usd):
        _record_blocked(prompt_tokens, operation, 'per_run_cost_cap')
        return ''
    if monthly_spend + estimated_run_cost > monthly_budget:
        _record_blocked(prompt_tokens, operation, 'monthly_budget_cap')
        return ''

    for attempt in range(3):
        try:
            response = requests.post(settings.ollama_base_url + '/api/generate', json={
                'model': settings.ollama_model, 'prompt': prompt, 'system': system, 'stream': False,
                'options': {'temperature': temperature, 'top_p': 0.9, 'num_predict': max_completion_tokens}
            }, timeout=45)
            if response.status_code == 429:
                USAGE['retries'] += 1
                time.sleep(2 ** attempt)
                continue
            response.raise_for_status()
            data = response.json()
            actual_prompt = int(data.get('prompt_eval_count', prompt_tokens))
            actual_completion = int(data.get('eval_count', count_tokens(data.get('response', ''))))
            cost = _record_usage(actual_prompt, actual_completion, operation=operation)
            USAGE['requests'] += 1
            USAGE['prompt_tokens'] += actual_prompt
            USAGE['completion_tokens'] += actual_completion
            USAGE['estimated_cost_usd'] += cost
            return data.get('response', '')
        except requests.RequestException:
            if attempt < 2:
                USAGE['retries'] += 1
                time.sleep(2 ** attempt)

    _record_usage(prompt_tokens, 0, status='failed', operation=operation)
    return ''


def ollama_embed(text):
    try:
        response = requests.post(settings.ollama_base_url + '/api/embeddings', json={
            'model': settings.ollama_embed_model, 'prompt': text
        }, timeout=20)
        response.raise_for_status()
        return response.json().get('embedding')
    except requests.RequestException:
        return None
