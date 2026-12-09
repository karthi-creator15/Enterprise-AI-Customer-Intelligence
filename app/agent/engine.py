import uuid, requests
from sqlalchemy.orm import Session
from app.db.models import PendingAction,AuditLog,CRMRecord,AgentMemory
from app.agent.tools import TOOL_SCHEMAS,TOOL_MODELS
from app.config import settings
from app.rag.engine import RAGEngine
from app.ml.tickets import predict_ticket
from app.security import guard_input
from app.llm import ollama_embed
WRITE_TOOLS={'draft_send_email_mock','update_crm_record_mock'}
class AgentEngine:
    def __init__(self,db:Session): self.db=db; self.rag=RAGEngine()
    def _audit(self,event,detail): self.db.add(AuditLog(event=event,detail=str(detail)[:4000])); self.db.commit()
    def run(self,goal):
        safe=guard_input(goal); low=safe.lower(); steps=[{'type':'thought','content':'Select a tool and respect approval boundaries.'}]
        memory_vector=ollama_embed(safe) if __import__('os').getenv('RAG_USE_OLLAMA_EMBEDDINGS','false').lower()=='true' else None
        self.db.add(AgentMemory(id=str(uuid.uuid4()),content=safe[:4000],embedding=memory_vector)); self.db.commit()
        tool='summary_report'; payload={'topic':safe}
        if any(w in low for w in ['email','send']): tool='draft_send_email_mock'; payload={'to':'demo@example.com','subject':'Draft','body':safe}
        elif 'crm' in low: tool='update_crm_record_mock'; payload={'record_id':'demo-customer-001','field':'note','value':safe}
        elif any(w in low for w in ['policy','leave','benefit']): tool='hybrid_rag_search'; payload={'question':safe}
        elif any(w in low for w in ['ticket','support']): tool='ml_nlp_prediction'; payload={'text':safe}
        elif any(w in low for w in ['sales','revenue','orders']): tool='query_sales_db'; payload={'metric':'revenue'}
        elif 'api' in low or 'fetch external' in low: tool='live_external_api_fetch'; payload={'url':'https://jsonplaceholder.typicode.com/users'}
        payload=TOOL_MODELS[tool].model_validate(payload).model_dump()
        steps.append({'type':'action','tool':tool,'schema':TOOL_SCHEMAS[tool],'payload':payload})
        if tool in WRITE_TOOLS:
            aid=str(uuid.uuid4()); self.db.add(PendingAction(id=aid,tool=tool,payload=payload,status='pending')); self.db.commit(); result={'status':'approval_required','action_id':aid}
        else: result=self.execute(tool,payload)
        steps.append({'type':'observation','content':result}); self._audit('agent_run',{'tool':tool,'result':result})
        return {'run_id':str(uuid.uuid4()),'steps':steps,'result':result,'iterations':len(steps),'max_iterations':min(15,settings.max_agent_steps)}
    def execute(self,tool,p):
        if tool=='hybrid_rag_search': return self.rag.answer(p['question'])
        if tool=='ml_nlp_prediction': return predict_ticket(p['text'])
        if tool=='query_sales_db':
            import pandas as pd; d=pd.read_csv('data/raw/sales.csv'); return {'orders':len(d),'revenue':float(d.amount.sum()),'average_order_value':float(d.amount.mean())}
        if tool=='live_external_api_fetch':
            if p['url']!='https://jsonplaceholder.typicode.com/users': return {'error':'External API domain is not allowlisted'}
            try:
                response=requests.get(p['url'],timeout=5); response.raise_for_status(); return {'status_code':response.status_code,'data':response.json()[:5]}
            except requests.RequestException as exc: return {'error':str(exc)}
        if tool=='summary_report': return {'summary':p['topic'][:300]}
        return {'status':'not_executed'}
def approve_action(db:Session,action_id,approved:bool):
    a=db.get(PendingAction,action_id)
    if not a: return None
    if a.status!='pending': return {'status':a.status}
    a.status='approved' if approved else 'rejected'
    if approved and a.tool=='update_crm_record_mock':
        rec=db.get(CRMRecord,a.payload['record_id']); fields=dict(rec.fields) if rec else {}; fields[a.payload['field']]=a.payload['value']; db.merge(CRMRecord(id=a.payload['record_id'],fields=fields))
    from datetime import datetime,timezone; a.resolved_at=datetime.now(timezone.utc)
    db.add(AuditLog(event='human_approval',detail=f'{action_id}:{a.status}')); db.commit()
    return {'action_id':action_id,'status':a.status,'execution':'mocked' if approved else 'not_executed'}
