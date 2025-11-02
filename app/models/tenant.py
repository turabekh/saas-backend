from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from .base import BaseModel


class Tenant(BaseModel, table=True):
    __tablename__ = "tenants"

    name: str = Field(max_length=255, nullable=False)
    slug: str = Field(max_length=255, unique=True, nullable=False, index=True)
    is_active: bool = Field(default=True, nullable=False)

    logo_url: Optional[str] = Field(default=None, max_length=500)
    primary_color: Optional[str] = Field(default="#1976D2", max_length=7)
    secondary_color: Optional[str] = Field(default="#26A69A", max_length=7)
    timezone: Optional[str] = Field(default="UTC", max_length=50)
    language: Optional[str] = Field(default="en", max_length=10)
    max_users: Optional[int] = Field(default=100)
    max_storage_gb: Optional[int] = Field(default=10)
    billing_email: Optional[str] = Field(default=None, max_length=255)

    settings: Optional[str] = Field(default=None)
