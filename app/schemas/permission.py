from pydantic import BaseModel, field_validator
from typing import Optional, Dict, Any, List
from uuid import UUID
from datetime import datetime


class PermissionCreate(BaseModel):
    name: str
    resource: str
    action: str
    description: Optional[str] = None

    @field_validator("resource", "action", mode="before")
    @classmethod
    def parse_from_name(cls, v, info):
        """Auto-parse resource and action from name if not provided"""
        if v is None and "name" in info.data:
            name = info.data["name"]
            if ":" in name:
                parts = name.split(":")
                if info.field_name == "resource":
                    return parts[0].strip()
                elif info.field_name == "action":
                    return parts[1].strip() if len(parts) > 1 else "read"
            elif "." in name:
                parts = name.split(".")
                if info.field_name == "resource":
                    return parts[0].strip()
                elif info.field_name == "action":
                    return parts[1].strip() if len(parts) > 1 else "read"
        return v


class PermissionResponse(BaseModel):
    id: UUID
    name: str
    resource: str
    action: str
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
