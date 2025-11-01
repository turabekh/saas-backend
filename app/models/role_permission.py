from sqlmodel import SQLModel, Field
from uuid import UUID
from .base import BaseModel


class RolePermission(BaseModel, table=True):
    __tablename__ = "role_permissions"

    role_id: UUID = Field(foreign_key="roles.id", nullable=False, index=True)
    permission_id: UUID = Field(foreign_key="permissions.id", nullable=False, index=True)
