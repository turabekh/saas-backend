from sqlmodel import SQLModel, Field
from uuid import UUID
from .base import BaseModel


class UserTenantRole(BaseModel, table=True):
    __tablename__ = "user_tenant_roles"

    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    tenant_id: UUID = Field(foreign_key="tenants.id", nullable=False, index=True)
    role_id: UUID = Field(foreign_key="roles.id", nullable=False, index=True)
