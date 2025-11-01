from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from uuid import UUID
from datetime import datetime


class PermissionCreate(BaseModel):
    name: str
    description: Optional[str] = None


class PermissionResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class ResourcePermissionGrant(BaseModel):
    user_id: UUID
    resource_type: str
    resource_id: Optional[str] = None
    permission: str
    conditions: Optional[Dict[str, Any]] = None
    expires_at: Optional[datetime] = None


class ResourcePermissionRevoke(BaseModel):
    user_id: UUID
    resource_type: str
    resource_id: Optional[str] = None
    permission: str


class ResourcePermissionCheck(BaseModel):
    resource_type: str
    resource_id: Optional[str] = None
    permission: str
    context: Optional[Dict[str, Any]] = None


class PermissionContextResponse(BaseModel):
    id: UUID
    user_id: UUID
    resource_type: str
    resource_id: Optional[str]
    permission: str
    granted: bool
    conditions: Optional[str]
    expires_at: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
