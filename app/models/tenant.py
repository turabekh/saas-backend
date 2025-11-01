from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from .base import BaseModel


class Tenant(BaseModel, table=True):
    __tablename__ = "tenants"

    name: str = Field(max_length=255, nullable=False)
    slug: str = Field(max_length=255, unique=True, nullable=False, index=True)
    is_active: bool = Field(default=True, nullable=False)
    settings: Optional[str] = Field(default=None)
