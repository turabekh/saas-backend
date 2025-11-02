from pydantic import BaseModel, field_validator
from typing import Optional
from uuid import UUID
from datetime import datetime
import re


class TenantCreate(BaseModel):
    name: str
    slug: str

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v):
        if not re.match(r"^[a-z0-9-]+$", v):
            raise ValueError("Slug must contain only lowercase letters, numbers, and hyphens")
        return v


class TenantUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None
    logo_url: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    timezone: Optional[str] = None
    language: Optional[str] = None
    max_users: Optional[int] = None
    max_storage_gb: Optional[int] = None
    billing_email: Optional[str] = None
    settings: Optional[str] = None

    @field_validator("primary_color", "secondary_color")
    @classmethod
    def validate_color(cls, v):
        if v and not re.match(r"^#[0-9A-Fa-f]{6}$", v):
            raise ValueError("Color must be a valid hex color (e.g., #1976D2)")
        return v


class TenantSettings(BaseModel):
    """Detailed tenant settings"""

    logo_url: Optional[str] = None
    primary_color: str = "#1976D2"
    secondary_color: str = "#26A69A"
    timezone: str = "UTC"
    language: str = "en"
    max_users: int = 100
    max_storage_gb: int = 10
    billing_email: Optional[str] = None
    settings: Optional[str] = None


class TenantResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    is_active: bool
    logo_url: Optional[str]
    primary_color: Optional[str]
    secondary_color: Optional[str]
    timezone: Optional[str]
    language: Optional[str]
    max_users: Optional[int]
    max_storage_gb: Optional[int]
    billing_email: Optional[str]
    settings: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TenantStats(BaseModel):
    """Tenant usage statistics"""

    total_users: int
    total_files: int
    storage_used_bytes: int
    storage_used_gb: float
    storage_limit_gb: int
    storage_percentage: float
    user_limit: int
    user_percentage: float
