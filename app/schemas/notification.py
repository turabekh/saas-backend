from pydantic import BaseModel
from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime


class NotificationCreate(BaseModel):
    user_id: UUID
    tenant_id: Optional[UUID] = None
    type: str
    title: str
    message: str
    action_url: Optional[str] = None
    action_label: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    priority: str = "normal"


class NotificationResponse(BaseModel):
    id: UUID
    user_id: UUID
    tenant_id: Optional[UUID]
    type: str
    title: str
    message: str
    read: bool
    read_at: Optional[datetime]
    action_url: Optional[str]
    action_label: Optional[str]
    data: Optional[str]
    priority: str
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationMarkRead(BaseModel):
    notification_ids: list[UUID]


class NotificationPreferenceUpdate(BaseModel):
    email_enabled: Optional[bool] = None
    email_invitations: Optional[bool] = None
    email_mentions: Optional[bool] = None
    email_file_shared: Optional[bool] = None
    email_role_changed: Optional[bool] = None
    email_digest: Optional[str] = None

    push_enabled: Optional[bool] = None
    push_invitations: Optional[bool] = None
    push_mentions: Optional[bool] = None
    push_file_shared: Optional[bool] = None

    inapp_enabled: Optional[bool] = None
    inapp_invitations: Optional[bool] = None
    inapp_mentions: Optional[bool] = None
    inapp_file_shared: Optional[bool] = None
    inapp_role_changed: Optional[bool] = None

    sms_enabled: Optional[bool] = None
    sms_security_alerts: Optional[bool] = None


class NotificationPreferenceResponse(BaseModel):
    id: UUID
    user_id: UUID
    email_enabled: bool
    email_invitations: bool
    email_mentions: bool
    email_file_shared: bool
    email_role_changed: bool
    email_digest: str
    push_enabled: bool
    push_invitations: bool
    push_mentions: bool
    push_file_shared: bool
    inapp_enabled: bool
    inapp_invitations: bool
    inapp_mentions: bool
    inapp_file_shared: bool
    inapp_role_changed: bool
    sms_enabled: bool
    sms_security_alerts: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
