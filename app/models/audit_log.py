from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from .base import BaseModel


class AuditLog(BaseModel, table=True):
    __tablename__ = "audit_logs"

    tenant_id: Optional[UUID] = Field(foreign_key="tenants.id", nullable=True, index=True)
    user_id: Optional[UUID] = Field(foreign_key="users.id", nullable=True, index=True)
    action: str = Field(max_length=100, nullable=False, index=True)
    resource_type: str = Field(max_length=50, nullable=False)
    resource_id: Optional[str] = Field(max_length=255, nullable=True)
    details: Optional[str] = Field(default=None)
    ip_address: Optional[str] = Field(max_length=45, nullable=True)
    user_agent: Optional[str] = Field(max_length=500, nullable=True)
    status: str = Field(max_length=20, nullable=False)
