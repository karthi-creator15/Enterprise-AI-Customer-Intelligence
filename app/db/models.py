from sqlalchemy import String, Text, DateTime, Boolean, Float, Integer, JSON, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base
class PendingAction(Base):
    __tablename__="pending_actions"
    id:Mapped[str]=mapped_column(String(36),primary_key=True); tool:Mapped[str]=mapped_column(String(80)); payload:Mapped[dict]=mapped_column(JSON); status:Mapped[str]=mapped_column(String(20),default="pending"); created_at:Mapped[str]=mapped_column(DateTime,server_default=func.now()); resolved_at:Mapped[str|None]=mapped_column(DateTime,nullable=True)
class AuditLog(Base):
    __tablename__="audit_logs"
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True); event:Mapped[str]=mapped_column(String(100)); detail:Mapped[str]=mapped_column(Text); created_at:Mapped[str]=mapped_column(DateTime,server_default=func.now())
class Conversation(Base):
    __tablename__="conversations"
    id:Mapped[str]=mapped_column(String(64),primary_key=True); messages:Mapped[list]=mapped_column(JSON,default=list); summary:Mapped[str]=mapped_column(Text,default="")
class CRMRecord(Base):
    __tablename__="crm_records"
    id:Mapped[str]=mapped_column(String(64),primary_key=True); fields:Mapped[dict]=mapped_column(JSON)

class AgentMemory(Base):
    __tablename__="agent_memories"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    content:Mapped[str]=mapped_column(Text)
    embedding:Mapped[list|None]=mapped_column(JSON,nullable=True)
    created_at:Mapped[str]=mapped_column(DateTime,server_default=func.now())


class UsageRecord(Base):
    __tablename__ = "usage_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(40), default="ollama")
    model: Mapped[str] = mapped_column(String(120))
    operation: Mapped[str] = mapped_column(String(80), default="generate")
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(20), default="success")
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now())

class BudgetSetting(Base):
    __tablename__ = "budget_settings"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default="default")
    monthly_budget_usd: Mapped[float] = mapped_column(Float, default=10.0)
    updated_at: Mapped[str] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
