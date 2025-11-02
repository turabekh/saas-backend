from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from datetime import datetime, timedelta
from .base import BaseModel


class PasswordReset(BaseModel, table=True):
    __tablename__ = "password_resets"

    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    token: str = Field(max_length=255, unique=True, nullable=False, index=True)
    expires_at: datetime = Field(nullable=False)
    used: bool = Field(default=False, nullable=False)
    used_at: Optional[datetime] = Field(default=None, nullable=True)

    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    def is_valid(self) -> bool:
        return not self.used and not self.is_expired()
