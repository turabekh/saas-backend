from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from typing import List, Optional
from uuid import UUID
from datetime import datetime
import json
from app.models import Notification, NotificationPreference, User
from app.schemas import NotificationCreate, NotificationPreferenceUpdate
from app.websockets.manager import manager


class NotificationService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_notification(
        self,
        notification_data: NotificationCreate,
        send_realtime: bool = True,
    ) -> Notification:
        """Create a notification and optionally send via WebSocket"""

        # Convert data dict to JSON string
        data_json = json.dumps(notification_data.data) if notification_data.data else None

        notification = Notification(
            user_id=notification_data.user_id,
            tenant_id=notification_data.tenant_id,
            type=notification_data.type,
            title=notification_data.title,
            message=notification_data.message,
            action_url=notification_data.action_url,
            action_label=notification_data.action_label,
            data=data_json,
            priority=notification_data.priority,
        )

        self.session.add(notification)
        await self.session.commit()
        await self.session.refresh(notification)

        # Send real-time notification via WebSocket
        if send_realtime and notification_data.tenant_id:
            await self._send_realtime_notification(notification)

        return notification

    async def _send_realtime_notification(self, notification: Notification):
        """Send notification via WebSocket"""
        channel = f"tenant:{notification.tenant_id}:user:{notification.user_id}"

        await manager.broadcast_to_channel(
            channel,
            {
                "type": "notification",
                "data": {
                    "id": str(notification.id),
                    "type": notification.type,
                    "title": notification.title,
                    "message": notification.message,
                    "action_url": notification.action_url,
                    "action_label": notification.action_label,
                    "priority": notification.priority,
                    "created_at": notification.created_at.isoformat(),
                },
            },
        )

    async def get_user_notifications(
        self,
        user_id: UUID,
        unread_only: bool = False,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Notification]:
        """Get notifications for a user"""
        query = select(Notification).where(Notification.user_id == user_id)

        if unread_only:
            query = query.where(Notification.read == False)

        query = query.order_by(Notification.created_at.desc()).offset(skip).limit(limit)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_unread_count(self, user_id: UUID) -> int:
        """Get count of unread notifications"""
        query = select(func.count(Notification.id)).where(
            and_(
                Notification.user_id == user_id,
                Notification.read == False,
            )
        )
        result = await self.session.execute(query)
        return result.scalar_one()

    async def mark_as_read(self, notification_ids: List[UUID], user_id: UUID):
        """Mark notifications as read"""
        query = select(Notification).where(
            and_(
                Notification.id.in_(notification_ids),
                Notification.user_id == user_id,
            )
        )
        result = await self.session.execute(query)
        notifications = list(result.scalars().all())

        for notification in notifications:
            notification.read = True
            notification.read_at = datetime.utcnow().isoformat()

        await self.session.commit()

    async def mark_all_as_read(self, user_id: UUID):
        """Mark all notifications as read for a user"""
        query = select(Notification).where(
            and_(
                Notification.user_id == user_id,
                Notification.read == False,
            )
        )
        result = await self.session.execute(query)
        notifications = list(result.scalars().all())

        for notification in notifications:
            notification.read = True
            notification.read_at = datetime.utcnow().isoformat()

        await self.session.commit()

    async def delete_notification(self, notification_id: UUID, user_id: UUID):
        """Delete a notification"""
        query = select(Notification).where(
            and_(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
        result = await self.session.execute(query)
        notification = result.scalar_one_or_none()

        if notification:
            await self.session.delete(notification)
            await self.session.commit()

    async def get_user_preferences(self, user_id: UUID) -> NotificationPreference:
        """Get or create notification preferences for a user"""
        result = await self.session.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        )
        preferences = result.scalar_one_or_none()

        if not preferences:
            # Create default preferences
            preferences = NotificationPreference(user_id=user_id)
            self.session.add(preferences)
            await self.session.commit()
            await self.session.refresh(preferences)

        return preferences

    async def update_user_preferences(
        self,
        user_id: UUID,
        preferences_data: NotificationPreferenceUpdate,
    ) -> NotificationPreference:
        """Update notification preferences"""
        preferences = await self.get_user_preferences(user_id)

        for key, value in preferences_data.model_dump(exclude_unset=True).items():
            setattr(preferences, key, value)

        await self.session.commit()
        await self.session.refresh(preferences)

        return preferences

    async def should_send_notification(
        self,
        user_id: UUID,
        notification_type: str,
        channel: str,  # "email", "push", "inapp", "sms"
    ) -> bool:
        """Check if notification should be sent based on user preferences"""
        preferences = await self.get_user_preferences(user_id)

        # Map notification types to preference fields
        type_map = {
            "invitation": f"{channel}_invitations",
            "mention": f"{channel}_mentions",
            "file_shared": f"{channel}_file_shared",
            "role_changed": f"{channel}_role_changed",
        }

        # Check if channel is enabled
        channel_enabled = getattr(preferences, f"{channel}_enabled", True)
        if not channel_enabled:
            return False

        # Check specific notification type
        pref_field = type_map.get(notification_type, None)
        if pref_field and hasattr(preferences, pref_field):
            return getattr(preferences, pref_field, True)

        return True
