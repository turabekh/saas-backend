from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import get_current_user
from app.schemas import (
    NotificationResponse,
    NotificationMarkRead,
    NotificationPreferenceUpdate,
    NotificationPreferenceResponse,
)
from app.services import NotificationService
from app.models import User


router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationResponse])
async def get_notifications(
    unread_only: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get user's notifications"""
    notification_service = NotificationService(session)
    return await notification_service.get_user_notifications(
        user_id=current_user.id,
        unread_only=unread_only,
        skip=skip,
        limit=limit,
    )


@router.get("/unread-count")
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get count of unread notifications"""
    notification_service = NotificationService(session)
    count = await notification_service.get_unread_count(current_user.id)
    return {"count": count}


@router.post("/mark-read")
async def mark_notifications_as_read(
    data: NotificationMarkRead,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Mark notifications as read"""
    notification_service = NotificationService(session)
    await notification_service.mark_as_read(data.notification_ids, current_user.id)
    return {"message": "Notifications marked as read"}


@router.post("/mark-all-read")
async def mark_all_as_read(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Mark all notifications as read"""
    notification_service = NotificationService(session)
    await notification_service.mark_all_as_read(current_user.id)
    return {"message": "All notifications marked as read"}


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Delete a notification"""
    notification_service = NotificationService(session)
    await notification_service.delete_notification(notification_id, current_user.id)
    return {"message": "Notification deleted"}


@router.get("/preferences", response_model=NotificationPreferenceResponse)
async def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get notification preferences"""
    notification_service = NotificationService(session)
    return await notification_service.get_user_preferences(current_user.id)


@router.patch("/preferences", response_model=NotificationPreferenceResponse)
async def update_notification_preferences(
    preferences: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Update notification preferences"""
    notification_service = NotificationService(session)
    return await notification_service.update_user_preferences(
        current_user.id,
        preferences,
    )
