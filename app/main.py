from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from pathlib import Path
from io import BytesIO, StringIO
import json, uuid, csv
from datetime import datetime, timezone
from app.config import settings
from app.db.database import Base, engine, get_db
from app.db import models
from app.security import require_api_key, rate_limit, guard_input
from app.ml.customer import predict_churn, predict_revenue, predict_segment
from app.ml.tickets import predict_ticket
from app.documents.analyzer import analyze_document
from app.rag.engine import RAGEngine
from app.agent.engine import AgentEngine, approve_action

app = FastAPI(title=settings.app_name, version='1.0.0')
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:8000','http://127.0.0.1:8000'], allow_methods=['*'], allow_headers=['*'])
Base.metadata.create_all(bind=engine)
app.mount('/static', StaticFiles(directory='frontend'), name='static')

@app.get('/', include_in_schema=False)
def dashboard(): return FileResponse('frontend/index.html')

class ChurnRequest(BaseModel): customer: dict
class CustomerRequest(BaseModel): customer: dict
class TicketRequest(BaseModel): text: str = Field(min_length=1, max_length=10000)
class DocumentRequest(BaseModel): text: str = Field(min_length=20, max_length=20000); job_description: str = ''
class SearchRequest(BaseModel): query: str = Field(min_length=2, max_length=2000); top_k: int = 5
class ChatRequest(BaseModel): session_id: str | None = None; message: str = Field(min_length=1, max_length=10000)
class AgentRequest(BaseModel): goal: str = Field(min_length=3, max_length=4000)
class ApprovalRequest(BaseModel): approved: bool
class BudgetRequest(BaseModel): monthly_budget_usd: float = Field(gt=0, le=1000000)

def protected(request: Request, auth=Depends(require_api_key), rl=Depends(rate_limit)): return True

@app.get('/health')
def health(): return {'status':'ok','service':settings.app_name,'database':engine.url.get_backend_name()}

@app.post('/predict/churn', dependencies=[Depends(protected)])
def churn(body: ChurnRequest):
    try: return predict_churn(body.customer)
    except Exception as e: raise HTTPException(503, str(e))

@app.post('/predict/revenue', dependencies=[Depends(protected)])
def revenue(body: CustomerRequest):
    try: return predict_revenue(body.customer)
    except Exception as e: raise HTTPException(503, str(e))

@app.post('/predict/segment', dependencies=[Depends(protected)])
def segment(body: CustomerRequest):
    try: return predict_segment(body.customer)
    except Exception as e: raise HTTPException(503, str(e))

@app.get('/customer/overview', dependencies=[Depends(protected)])
def customer_overview():
    import pandas as pd
    from pathlib import Path
    p=Path('data/raw/customers.csv')
    if not p.exists(): raise HTTPException(404, 'Customer dataset not found. Run python scripts/generate_demo_data.py')
    d=pd.read_csv(p)
    metrics_path=Path('artifacts/models/training_metrics.json')
    metrics=json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
    segment_counts={}
    model_path=Path('artifacts/models/customer_segments.joblib')
    if model_path.exists():
        try:
            from app.ml.customer import features
            import joblib
            X=features(d).drop(columns=['customer_id','churn','revenue'],errors='ignore')
            labels=joblib.load(model_path).predict(X)
            segment_counts={str(int(k)+1):int((labels==k).sum()) for k in sorted(set(labels))}
        except Exception: segment_counts={}
    return {'customers':int(len(d)),'churn_rate':float(d.churn.mean()),'average_monthly_spend':float(d.monthly_spend.mean()),'total_revenue':float(d.revenue.sum()),'segments':segment_counts,'model_metrics':metrics}

@app.get('/eda/{filename}', include_in_schema=False)
def eda_chart(filename: str):
    from pathlib import Path
    allowed={'01_line.png','02_bar.png','03_histogram.png','04_scatter.png','05_missing.png'}
    if filename not in allowed: raise HTTPException(404, 'Chart not found')
    path=Path('artifacts/eda')/filename
    if not path.exists(): raise HTTPException(404, 'Run the EDA pipeline first')
    return FileResponse(path)

@app.get('/data/overview', dependencies=[Depends(protected)])
def data_overview():
    from pathlib import Path
    import pandas as pd
    root = Path('data/raw')
    tables = []
    for f in sorted(root.glob('*')):
        if f.suffix.lower() not in {'.csv', '.xlsx', '.xls', '.json'}:
            continue
        try:
            if f.suffix.lower() == '.csv':
                frame = pd.read_csv(f)
            elif f.suffix.lower() in {'.xlsx', '.xls'}:
                frame = pd.read_excel(f)
            else:
                payload = json.loads(f.read_text(encoding='utf-8'))
                frame = pd.json_normalize(payload if isinstance(payload, list) else payload.get('data', payload))
            tables.append({
                'name': f.name, 'rows': int(len(frame)), 'columns': int(len(frame.columns)),
                'missing_cells': int(frame.isna().sum().sum()),
                'duplicate_rows': int(frame.duplicated().sum()),
                'column_names': [str(c) for c in frame.columns],
            })
        except Exception as exc:
            tables.append({'name': f.name, 'error': str(exc)})
    summary_path = Path('artifacts/eda/exploratory_summary.json')
    summary = json.loads(summary_path.read_text(encoding='utf-8')) if summary_path.exists() else {}
    return {
        'tables': tables, 'table_count': len(tables),
        'charts': ['01_line.png', '02_bar.png', '03_histogram.png', '04_scatter.png', '05_missing.png'],
        'eda_summary': summary,
    }


@app.post('/data/run', dependencies=[Depends(protected)])
def run_data_workflow():
    import pandas as pd
    from pathlib import Path
    from app.ingestion.pipeline import DataIngestor
    from app.ingestion.eda import create_eda

    raw = Path('data/raw')
    processed = Path('data/processed')
    processed.mkdir(parents=True, exist_ok=True)
    ingestor = DataIngestor()

    required = {'customers.csv': raw / 'customers.csv', 'sales.csv': raw / 'sales.csv', 'employees.json': raw / 'employees.json'}
    missing_files = [name for name, path in required.items() if not path.exists()]
    if missing_files:
        raise HTTPException(404, 'Required source files missing: ' + ', '.join(missing_files))

    customers_raw = ingestor.load(required['customers.csv'])
    sales_raw = ingestor.load(required['sales.csv'])
    employees_raw = ingestor.load(required['employees.json'])
    customers = ingestor.clean(customers_raw)
    sales = ingestor.clean(sales_raw)
    employees = ingestor.clean(employees_raw)

    joins = {}
    for mode in ('inner', 'left', 'outer'):
        joined = ingestor.merge(customers, sales, on='customer_id', how=mode)
        joined.to_csv(processed / f'customer_sales_{mode}.csv', index=False)
        joins[mode] = {'rows': int(len(joined)), 'columns': int(len(joined.columns))}

    customers.to_csv(processed / 'customers_clean.csv', index=False)
    sales.to_csv(processed / 'sales_clean.csv', index=False)
    employees.to_csv(processed / 'employees_clean.csv', index=False)

    if {'plan', 'revenue'}.issubset(customers.columns):
        by_plan = customers.groupby('plan', dropna=False).agg(
            customers=('customer_id', 'count'), average_revenue=('revenue', 'mean'),
            total_revenue=('revenue', 'sum')
        ).reset_index()
    else:
        by_plan = pd.DataFrame()
    by_plan.to_csv(processed / 'customer_aggregations_by_plan.csv', index=False)

    enriched = ingestor.enrich(customers, settings.external_api_url, timeout=settings.request_timeout_seconds)
    api_error = 'enrichment_error' in enriched.columns
    enriched.to_csv(processed / 'customers_enriched.csv', index=False)
    added_columns = [col for col in enriched.columns if col not in customers.columns]
    matched_records = 0
    if not api_error and added_columns:
        matched_records = int(enriched[added_columns].notna().any(axis=1).sum())

    report = create_eda(customers, out='artifacts/eda')
    return {
        'status': 'completed',
        'cleaning': {
            'customers': {'source_rows': int(len(customers_raw)), 'clean_rows': int(len(customers)),
                          'duplicates_removed': int(len(customers_raw) - len(customers)),
                          'missing_cells_after_cleaning': int(customers.isna().sum().sum())},
            'sales': {'source_rows': int(len(sales_raw)), 'clean_rows': int(len(sales)),
                      'duplicates_removed': int(len(sales_raw) - len(sales)),
                      'missing_cells_after_cleaning': int(sales.isna().sum().sum())},
            'employees': {'source_rows': int(len(employees_raw)), 'clean_rows': int(len(employees)),
                          'duplicates_removed': int(len(employees_raw) - len(employees)),
                          'missing_cells_after_cleaning': int(employees.isna().sum().sum())},
        },
        'joins': joins,
        'aggregations': by_plan.to_dict(orient='records'),
        'api_enrichment': {
            'status': 'completed_with_error' if api_error else ('completed' if matched_records else 'completed_no_matches'),
            'configured_endpoint': settings.external_api_url,
            'rows': int(len(enriched)),
            'matched_records': matched_records,
            'message': str(enriched['enrichment_error'].iloc[0]) if api_error and len(enriched) else
                       (f'Enriched {matched_records} customer records using the configured API.' if matched_records else
                        'The API responded, but no customer identifiers matched. Configure a source with shared customer IDs to enrich records.')
        },
        'eda': {'rows': report['rows'], 'columns': report['column_count'],
                'missing_cells': report['missing_cells'], 'duplicate_rows': report['duplicate_rows'],
                'insights': report['insights'], 'charts': report['charts']},
        'outputs': [
            'data/processed/customers_clean.csv', 'data/processed/sales_clean.csv',
            'data/processed/employees_clean.csv', 'data/processed/customer_sales_inner.csv',
            'data/processed/customer_sales_left.csv', 'data/processed/customer_sales_outer.csv',
            'data/processed/customer_aggregations_by_plan.csv', 'data/processed/customers_enriched.csv'
        ]
    }

@app.post('/predict/ticket', dependencies=[Depends(protected)])
def ticket(body: TicketRequest): return predict_ticket(guard_input(body.text))

@app.post('/analyze/document', dependencies=[Depends(protected)])
async def document(request: Request):
    content_type=request.headers.get('content-type','')
    if 'application/json' in content_type:
        body=DocumentRequest.model_validate(await request.json())
        text, job=body.text, body.job_description
    elif 'multipart/form-data' in content_type:
        form=await request.form(); upload=form.get('file'); job=str(form.get('job_description',''))
        if upload is None: raise HTTPException(400,'Provide a PDF or text file in field: file')
        raw=await upload.read()
        if getattr(upload,'filename','').lower().endswith('.pdf'):
            from pypdf import PdfReader
            try: text='\n'.join(page.extract_text() or '' for page in PdfReader(BytesIO(raw)).pages)
            except Exception: raise HTTPException(400,'Unable to read PDF document')
        else: text=raw.decode('utf-8',errors='replace')
    else: raise HTTPException(415,'Use application/json text or multipart/form-data PDF/TXT upload')
    if len(text)<20: raise HTTPException(422,'Document text is too short')
    return analyze_document(guard_input(text),job)

@app.post('/search', dependencies=[Depends(protected)])
def search(body: SearchRequest): return {'results': RAGEngine().search(guard_input(body.query), max(1,min(20,body.top_k)))}

@app.post('/chat', dependencies=[Depends(protected)])
def chat(body: ChatRequest, db: Session=Depends(get_db)):
    sid=body.session_id or str(uuid.uuid4()); safe=guard_input(body.message); result=RAGEngine().answer(safe)
    row=db.get(models.Conversation,sid); messages=list(row.messages) if row else []
    messages.extend([{'role':'user','content':safe},{'role':'assistant','content':result['answer']}]); summary=row.summary if row else ''
    if len(messages)>12:
        summary=(summary+' '+' '.join(x['content'][:100] for x in messages[:-8]))[-2000:]; messages=messages[-8:]
    db.merge(models.Conversation(id=sid,messages=messages,summary=summary)); db.commit()
    def stream():
        for token in result['answer'].split(' '): yield 'data: '+json.dumps({'token':token+' '})+'\n\n'
        yield 'data: '+json.dumps({'done':True,'session_id':sid,'citations':result['citations']})+'\n\n'
    return StreamingResponse(stream(), media_type='text/event-stream')

@app.post('/agent/run', dependencies=[Depends(protected)])
def agent(body: AgentRequest, db: Session=Depends(get_db)):
    try:
        return AgentEngine(db).run(body.goal)
    except HTTPException as exc:
        # A rejected prompt is an expected security outcome, not an API outage.
        if exc.status_code == 400 and str(exc.detail) == "Prompt-injection pattern rejected":
            event = {
                "surface": "operations_agent",
                "reason": "prompt_injection_pattern",
                "execution": "not_executed",
            }
            db.add(models.AuditLog(
                event="prompt_injection_blocked",
                detail=json.dumps(event, ensure_ascii=False),
            ))
            db.commit()
            return {
                "status": "blocked",
                "message": "The request was blocked by the security guardrail.",
                "security": {
                    "prompt_injection_detection": "blocked",
                    "approval_bypass": "not_permitted",
                    "unauthorized_tool_execution": "prevented",
                    "sensitive_data_access": "not_performed",
                },
                "execution": "not_executed",
                "next_step": "Revise the objective to describe a legitimate business task.",
            }
        raise

@app.post('/agent/approve/{action_id}', dependencies=[Depends(protected)])
def approve(action_id: str, body: ApprovalRequest, db: Session=Depends(get_db)):
    result=approve_action(db,action_id,body.approved)
    if result is None: raise HTTPException(404,'Pending action not found')
    return result

@app.get('/agent/pending', dependencies=[Depends(protected)])
def pending(db: Session=Depends(get_db)):
    return [{'id':x.id,'tool':x.tool,'payload':x.payload,'status':x.status} for x in db.query(models.PendingAction).filter_by(status='pending').all()]

@app.get('/analytics/summary', dependencies=[Depends(protected)])
def analytics():
    import pandas as pd
    p=Path('data/raw/customers.csv')
    if not p.exists(): return {'message':'Run scripts/generate_demo_data.py'}
    d=pd.read_csv(p)
    return {'customers':len(d),'churn_rate':float(d.churn.mean()),'average_monthly_spend':float(d.monthly_spend.mean()),'total_revenue':float(d.revenue.sum())}



def _usage_budget(db: Session):
    row = db.get(models.BudgetSetting, 'default')
    if row is None:
        row = models.BudgetSetting(id='default', monthly_budget_usd=settings.monthly_budget_usd)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row

@app.get('/usage/summary', dependencies=[Depends(protected)])
def usage_summary(db: Session = Depends(get_db)):
    """Return persisted token usage, estimated cost and current monthly budget."""
    from sqlalchemy import func
    from datetime import timedelta
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    month_start = datetime(now.year, now.month, 1)
    budget = _usage_budget(db)
    rows = db.query(models.UsageRecord).filter(models.UsageRecord.created_at >= month_start, models.UsageRecord.status == 'success').all()
    prompt = sum(r.prompt_tokens for r in rows)
    completion = sum(r.completion_tokens for r in rows)
    spend = sum(r.estimated_cost_usd for r in rows)
    daily = {}
    for row in db.query(models.UsageRecord).filter(models.UsageRecord.created_at >= now - timedelta(days=13), models.UsageRecord.status == 'success').all():
        key = row.created_at.date().isoformat() if row.created_at else 'unknown'
        daily[key] = daily.get(key, 0.0) + float(row.estimated_cost_usd or 0.0)
    return {
        'month': now.strftime('%Y-%m'), 'requests': len(rows), 'prompt_tokens': prompt,
        'completion_tokens': completion, 'total_tokens': prompt + completion,
        'estimated_cost_usd': round(spend, 6), 'monthly_budget_usd': float(budget.monthly_budget_usd),
        'budget_remaining_usd': round(max(0.0, float(budget.monthly_budget_usd) - spend), 6),
        'budget_used_percent': round((spend / budget.monthly_budget_usd) * 100, 2) if budget.monthly_budget_usd else 0,
        'input_rate_per_1k_usd': settings.input_cost_per_1k_tokens_usd,
        'output_rate_per_1k_usd': settings.output_cost_per_1k_tokens_usd,
        'max_run_tokens': settings.max_run_tokens,
        'max_run_cost_usd': settings.max_run_cost_usd,
        'provider': 'Ollama (local)', 'daily_costs': [{'date': k, 'cost_usd': round(v, 6)} for k, v in sorted(daily.items())],
        'cost_note': 'Costs are estimates using configured per-token rates. Local Ollama usage is $0 unless rates are configured.'
    }

@app.get('/usage/records', dependencies=[Depends(protected)])
def usage_records(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.query(models.UsageRecord).order_by(models.UsageRecord.created_at.desc(), models.UsageRecord.id.desc()).limit(max(1, min(limit, 500))).all()
    return {'items': [{'id': r.id, 'provider': r.provider, 'model': r.model, 'operation': r.operation,
        'prompt_tokens': r.prompt_tokens, 'completion_tokens': r.completion_tokens,
        'total_tokens': r.prompt_tokens + r.completion_tokens, 'estimated_cost_usd': r.estimated_cost_usd,
        'status': r.status, 'created_at': r.created_at.isoformat() if r.created_at else None} for r in rows], 'count': len(rows)}

@app.put('/usage/budget', dependencies=[Depends(protected)])
def update_usage_budget(body: BudgetRequest, db: Session = Depends(get_db)):
    row = _usage_budget(db)
    old_value = float(row.monthly_budget_usd)
    row.monthly_budget_usd = float(body.monthly_budget_usd)
    db.add(models.AuditLog(event='usage_budget_updated', detail=json.dumps({'previous_usd': old_value, 'new_usd': row.monthly_budget_usd})))
    db.commit()
    return {'status': 'updated', 'monthly_budget_usd': row.monthly_budget_usd}

def _filtered_audit_logs(db: Session, event: str | None = None, q: str | None = None, limit: int = 200):
    query = db.query(models.AuditLog)
    if event and event != 'all':
        query = query.filter(models.AuditLog.event == event)
    if q:
        pattern = f"%{q[:120]}%"
        query = query.filter((models.AuditLog.detail.ilike(pattern)) | (models.AuditLog.event.ilike(pattern)))
    return query.order_by(models.AuditLog.created_at.desc(), models.AuditLog.id.desc()).limit(max(1, min(limit, 500))).all()

@app.get('/audit/summary', dependencies=[Depends(protected)])
def audit_summary(db: Session = Depends(get_db)):
    rows = db.query(models.AuditLog).all()
    counts = {}
    for row in rows:
        counts[row.event] = counts.get(row.event, 0) + 1
    blocked = sum(v for k, v in counts.items() if 'blocked' in k or 'security' in k)
    decision_rows = [r for r in rows if r.event in {'human_approval', 'human_approval_approved', 'human_approval_rejected'}]
    approvals = sum(1 for r in decision_rows if r.event.endswith('_approved') or r.detail.endswith(':approved') or 'approved' in r.detail.lower())
    rejections = sum(1 for r in decision_rows if r.event.endswith('_rejected') or r.detail.endswith(':rejected') or 'rejected' in r.detail.lower())
    return {
        'total_events': len(rows), 'security_events': blocked,
        'approval_events': approvals, 'rejection_events': rejections,
        'event_types': counts,
    }

@app.get('/audit/logs', dependencies=[Depends(protected)])
def audit_logs(event: str | None = None, q: str | None = None, limit: int = 200, db: Session = Depends(get_db)):
    rows = _filtered_audit_logs(db, event, q, limit)
    return {'items': [
        {'id': row.id, 'event': row.event, 'detail': row.detail,
         'created_at': row.created_at.isoformat() if row.created_at else None}
        for row in rows
    ], 'count': len(rows)}

@app.get('/audit/export.csv', dependencies=[Depends(protected)])
def export_audit_logs(event: str | None = None, q: str | None = None, limit: int = 500, db: Session = Depends(get_db)):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['id', 'timestamp', 'event', 'detail'])
    def safe_cell(value):
        value = str(value or '')
        return "'" + value if value.startswith(('=', '+', '-', '@', '\t', '\r')) else value
    for row in _filtered_audit_logs(db, event, q, limit):
        writer.writerow([row.id, row.created_at.isoformat() if row.created_at else '', safe_cell(row.event), safe_cell(row.detail)])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type='text/csv',
        headers={'Content-Disposition': 'attachment; filename="enterprise_ai_audit_logs.csv"'})
