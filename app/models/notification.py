from sqlmodel import SQLModel, Field
from typing import Optional
from uuid import UUID
from .base import BaseModel


class Notification(BaseModel, table=True):
    __tablename__ = "notifications"

    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True)
    tenant_id: Optional[UUID] = Field(foreign_key="tenants.id", nullable=True, index=True)

    type: str = Field(
        max_length=50, nullable=False, index=True
    )  # e.g., "user_invited", "file_uploaded"
    title: str = Field(max_length=255, nullable=False)
    message: str = Field(max_length=1000, nullable=False)

    read: bool = Field(default=False, nullable=False, index=True)
    read_at: Optional[str] = Field(default=None)

    action_url: Optional[str] = Field(max_length=500, default=None)
    action_label: Optional[str] = Field(max_length=100, default=None)

    data: Optional[str] = Field(default=None)  # JSON string for additional data
    priority: str = Field(default="normal", max_length=20)  # low, normal, high, urgent

    sent_email: bool = Field(default=False, nullable=False)
    sent_push: bool = Field(default=False, nullable=False)
    sent_sms: bool = Field(default=False, nullable=False)


class NotificationPreference(BaseModel, table=True):
    __tablename__ = "notification_preferences"

    user_id: UUID = Field(foreign_key="users.id", nullable=False, index=True, unique=True)

    # Email notifications
    email_enabled: bool = Field(default=True, nullable=False)
    email_invitations: bool = Field(default=True, nullable=False)
    email_mentions: bool = Field(default=True, nullable=False)
    email_file_shared: bool = Field(default=True, nullable=False)
    email_role_changed: bool = Field(default=True, nullable=False)
    email_digest: str = Field(default="daily", max_length=20)  # instant, daily, weekly, never

    # Push notifications
    push_enabled: bool = Field(default=True, nullable=False)
    push_invitations: bool = Field(default=True, nullable=False)
    push_mentions: bool = Field(default=True, nullable=False)
    push_file_shared: bool = Field(default=True, nullable=False)

    # In-app notifications
    inapp_enabled: bool = Field(default=True, nullable=False)
    inapp_invitations: bool = Field(default=True, nullable=False)
    inapp_mentions: bool = Field(default=True, nullable=False)
    inapp_file_shared: bool = Field(default=True, nullable=False)
    inapp_role_changed: bool = Field(default=True, nullable=False)

    # SMS notifications
    sms_enabled: bool = Field(default=False, nullable=False)
    sms_security_alerts: bool = Field(default=True, nullable=False)
