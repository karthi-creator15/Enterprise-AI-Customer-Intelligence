import json
from app.agent.engine import AgentEngine, approve_action
from app.db.database import SessionLocal
from app.db.models import AgentMemory, CRMRecord, PendingAction


def test_agent_builds_multi_step_plan_and_uses_memory(monkeypatch):
    monkeypatch.setattr('app.agent.engine.ollama_generate', lambda *a, **k: '')
    db = SessionLocal()
    try:
        result = AgentEngine(db).run('Analyze sales revenue and classify this support ticket: payment failed')
        actions = [x['tool'] for x in result['steps'] if x['type'] == 'action']
        assert actions == ['query_sales_db', 'ml_nlp_prediction']
        assert result['iterations'] == 2
        assert len(result['observations']) == 2
        assert result['planner'] == 'safe_local_fallback'
        # A second run can retrieve prior objective text as long-term memory context.
        second = AgentEngine(db).run('Analyze sales revenue again')
        assert second['memory_used'] >= 1
    finally:
        db.close()


def test_agent_pauses_after_read_tools_before_mock_write(monkeypatch):
    monkeypatch.setattr('app.agent.engine.ollama_generate', lambda *a, **k: '')
    db = SessionLocal()
    try:
        result = AgentEngine(db).run('Check sales revenue and draft an email about the result')
        assert result['result']['status'] == 'approval_required'
        assert [x['tool'] for x in result['steps'] if x['type'] == 'action'] == ['query_sales_db', 'draft_send_email_mock']
        pending = db.get(PendingAction, result['result']['action_id'])
        assert pending is not None and pending.status == 'pending'
        approved = approve_action(db, pending.id, True)
        assert approved['execution'] == 'mocked'
        assert approved['status'] == 'approved'
    finally:
        db.close()


def test_agent_reject_does_not_execute_mock_crm_write(monkeypatch):
    monkeypatch.setattr('app.agent.engine.ollama_generate', lambda *a, **k: '')
    db = SessionLocal()
    try:
        before = db.get(CRMRecord, 'demo-customer-001')
        before_fields = dict(before.fields) if before else None
        result = AgentEngine(db).run('Update CRM customer record with a follow-up note')
        action_id = result['result']['action_id']
        rejected = approve_action(db, action_id, False)
        assert rejected['status'] == 'rejected'
        assert rejected['execution'] == 'not_executed'
        after = db.get(CRMRecord, 'demo-customer-001')
        assert (dict(after.fields) if after else None) == before_fields
    finally:
        db.close()
