from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from .base import BaseModel


class UserAuthProvider(BaseModel, table=True):
    __tablename__ = "user_auth_providers"

    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    provider: str = Field(max_length=50, nullable=False)
    provider_user_id: str = Field(max_length=255, nullable=False)
    provider_data: Optional[str] = Field(default=None)
