from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from datetime import datetime, timedelta
from .base import BaseModel


class Invitation(BaseModel, table=True):
    __tablename__ = "invitations"

    tenant_id: UUID = Field(foreign_key="tenants.id", nullable=False, index=True)
    email: str = Field(max_length=255, nullable=False, index=True)
    role_id: Optional[UUID] = Field(foreign_key="roles.id", nullable=True)
    invited_by: UUID = Field(foreign_key="users.id", nullable=False)
    token: str = Field(max_length=255, unique=True, nullable=False, index=True)
    status: str = Field(max_length=20, default="pending", nullable=False)
    expires_at: datetime = Field(nullable=False)
    accepted_at: Optional[datetime] = Field(default=None, nullable=True)

    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    def is_valid(self) -> bool:
        return self.status == "pending" and not self.is_expired()
