from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime


class FileUploadResponse(BaseModel):
    id: UUID
    filename: str
    original_filename: str
    file_size: int
    mime_type: str
    is_public: bool
    download_url: str
    created_at: datetime

    class Config:
        from_attributes = True


class FileListResponse(BaseModel):
    id: UUID
    filename: str
    original_filename: str
    file_size: int
    mime_type: str
    is_public: bool
    created_at: datetime

    class Config:
        from_attributes = True
