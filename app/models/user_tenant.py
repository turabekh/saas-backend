from sqlmodel import SQLModel, Field
from uuid import UUID
from .base import BaseModel


class UserTenant(BaseModel, table=True):
    __tablename__ = "user_tenants"

    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    tenant_id: UUID = Field(foreign_key="tenants.id", nullable=False, index=True)
    is_active: bool = Field(default=True, nullable=False)
