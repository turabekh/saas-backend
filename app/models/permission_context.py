from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from .base import BaseModel


class PermissionContext(BaseModel, table=True):
    __tablename__ = "permission_contexts"

    tenant_id: UUID = Field(foreign_key="tenants.id", nullable=False, index=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    resource_type: str = Field(max_length=50, nullable=False, index=True)
    resource_id: Optional[str] = Field(max_length=255, nullable=True, index=True)
    permission: str = Field(max_length=100, nullable=False)
    granted: bool = Field(default=True, nullable=False)
    conditions: Optional[str] = Field(default=None)  # JSON string for ABAC conditions
    expires_at: Optional[str] = Field(default=None)
