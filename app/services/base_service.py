from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from app.services.audit_service import AuditService
    from app.services.notification_service import NotificationService


class BaseService:
    """Base service class with common dependencies and helper methods"""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: Optional["AuditService"] = None,
        notification_service: Optional["NotificationService"] = None,
    ):
        self.session = session
        self._audit_service = audit_service
        self._notification_service = notification_service

    async def log_audit(
        self,
        action: str,
        resource_type: str,
        status: str = "success",
        tenant_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        resource_id: Optional[str] = None,
        details: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ):
        """Helper method to log audit events"""
        if self._audit_service:
            try:
                await self._audit_service.log(
                    action=action,
                    resource_type=resource_type,
                    status=status,
                    tenant_id=tenant_id,
                    user_id=user_id,
                    resource_id=resource_id,
                    details=details,
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            except Exception as e:
                # Don't fail the main operation if audit logging fails
                print(f"Audit logging failed: {e}")

    async def send_notification(
        self,
        user_id: UUID,
        type: str,
        title: str,
        message: str,
        tenant_id: Optional[UUID] = None,
        action_url: Optional[str] = None,
        action_label: Optional[str] = None,
        priority: str = "normal",
        data: Optional[dict] = None,
    ):
        """Helper method to send notifications"""
        if self._notification_service:
            try:
                from app.schemas import NotificationCreate

                await self._notification_service.create_notification(
                    NotificationCreate(
                        user_id=user_id,
                        tenant_id=tenant_id,
                        type=type,
                        title=title,
                        message=message,
                        action_url=action_url,
                        action_label=action_label,
                        priority=priority,
                        data=data,
                    ),
                    send_realtime=True,
                )
            except Exception as e:
                # Don't fail the main operation if notification fails
                print(f"Notification sending failed: {e}")
