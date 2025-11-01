from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from .base import BaseModel


class File(BaseModel, table=True):
    __tablename__ = "files"

    tenant_id: UUID = Field(foreign_key="tenants.id", nullable=False, index=True)
    uploaded_by: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    filename: str = Field(max_length=255, nullable=False)
    original_filename: str = Field(max_length=255, nullable=False)
    file_path: str = Field(max_length=500, nullable=False)
    file_size: int = Field(nullable=False)
    mime_type: str = Field(max_length=100, nullable=False)
    storage_provider: str = Field(max_length=50, nullable=False)
    is_public: bool = Field(default=False, nullable=False)
    extra_data: Optional[str] = Field(default=None)
