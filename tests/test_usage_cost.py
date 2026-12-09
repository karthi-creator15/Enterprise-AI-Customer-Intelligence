from datetime import datetime
from app.db.database import SessionLocal
from app.db import models
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)
HEADERS = {'x-api-key': 'test-key'}


def test_usage_summary_and_records_are_protected():
    assert client.get('/usage/summary').status_code == 401
    summary = client.get('/usage/summary', headers=HEADERS)
    records = client.get('/usage/records', headers=HEADERS)
    assert summary.status_code == 200
    assert summary.json()['monthly_budget_usd'] > 0
    assert records.status_code == 200
    assert isinstance(records.json()['items'], list)


def test_update_monthly_budget_is_persisted_and_audited():
    response = client.put('/usage/budget', headers=HEADERS, json={'monthly_budget_usd': 25.5})
    assert response.status_code == 200
    assert response.json()['monthly_budget_usd'] == 25.5
    summary = client.get('/usage/summary', headers=HEADERS).json()
    assert summary['monthly_budget_usd'] == 25.5
    db = SessionLocal()
    try:
        assert db.query(models.AuditLog).filter_by(event='usage_budget_updated').count() >= 1
    finally:
        db.close()


def test_usage_budget_rejects_invalid_values():
    assert client.put('/usage/budget', headers=HEADERS, json={'monthly_budget_usd': 0}).status_code == 422
    assert client.put('/usage/budget', headers=HEADERS, json={'monthly_budget_usd': -5}).status_code == 422


def test_successful_ollama_generation_persists_token_usage(monkeypatch):
    from app import llm

    class FakeResponse:
        status_code = 200
        def raise_for_status(self):
            return None
        def json(self):
            return {'response': 'hello world', 'prompt_eval_count': 12, 'eval_count': 2}

    monkeypatch.setattr(llm.requests, 'post', lambda *args, **kwargs: FakeResponse())
    monkeypatch.setattr(llm.settings, 'input_cost_per_1k_tokens_usd', 0.1)
    monkeypatch.setattr(llm.settings, 'output_cost_per_1k_tokens_usd', 0.2)
    monkeypatch.setattr(llm.settings, 'max_run_cost_usd', 5.0)
    assert llm.ollama_generate('test prompt') == 'hello world'
    db = SessionLocal()
    try:
        row = db.query(models.UsageRecord).order_by(models.UsageRecord.id.desc()).first()
        assert row is not None
        assert row.prompt_tokens == 12
        assert row.completion_tokens == 2
        assert round(row.estimated_cost_usd, 6) == 0.0016
    finally:
        db.close()



def test_generation_is_blocked_and_audited_when_prompt_exceeds_run_token_cap(monkeypatch):
    from app import llm
    from sqlalchemy import desc

    monkeypatch.setattr(llm.settings, 'max_run_tokens', 2)
    monkeypatch.setattr(llm, 'count_tokens', lambda text: 2 if text == 'prompt' else 1)
    monkeypatch.setattr(llm.requests, 'post', lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('LLM must not be called')))
    assert llm.ollama_generate('prompt', system='system') == ''
    db = SessionLocal()
    try:
        row = db.query(models.UsageRecord).order_by(desc(models.UsageRecord.id)).first()
        assert row.status == 'blocked'
        assert row.operation == 'generate'
        assert db.query(models.AuditLog).filter_by(event='usage_limit_blocked').count() >= 1
    finally:
        db.close()


def test_generation_is_blocked_when_estimated_run_cost_exceeds_cap(monkeypatch):
    from app import llm

    monkeypatch.setattr(llm.settings, 'max_run_tokens', 100)
    monkeypatch.setattr(llm.settings, 'max_run_cost_usd', 0.000001)
    monkeypatch.setattr(llm.settings, 'input_cost_per_1k_tokens_usd', 1.0)
    monkeypatch.setattr(llm.settings, 'output_cost_per_1k_tokens_usd', 1.0)
    monkeypatch.setattr(llm, 'count_tokens', lambda text: 10)
    monkeypatch.setattr(llm.requests, 'post', lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('LLM must not be called')))
    assert llm.ollama_generate('prompt') == ''



def test_generation_is_blocked_when_monthly_budget_would_be_exceeded(monkeypatch):
    from app import llm

    db = SessionLocal()
    try:
        row = db.get(models.BudgetSetting, 'default')
        if row is None:
            row = models.BudgetSetting(id='default', monthly_budget_usd=0.00001)
            db.add(row)
        else:
            row.monthly_budget_usd = 0.00001
        db.commit()
    finally:
        db.close()

    monkeypatch.setattr(llm.settings, 'max_run_tokens', 100)
    monkeypatch.setattr(llm.settings, 'max_run_cost_usd', 10.0)
    monkeypatch.setattr(llm.settings, 'input_cost_per_1k_tokens_usd', 1.0)
    monkeypatch.setattr(llm.settings, 'output_cost_per_1k_tokens_usd', 1.0)
    monkeypatch.setattr(llm, 'count_tokens', lambda text: 10)
    monkeypatch.setattr(llm.requests, 'post', lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('LLM must not be called')))
    assert llm.ollama_generate('prompt') == ''
