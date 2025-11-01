from .celery_app import celery_app
from typing import Dict, Any, Optional
import asyncio
from app.services import email_service


@celery_app.task(name="send_notification")
def send_notification(tenant_id: str, user_id: str, message: str):
    return {"tenant_id": tenant_id, "user_id": user_id, "message": message, "status": "sent"}


@celery_app.task(name="process_data")
def process_data(tenant_id: str, data: Dict[str, Any]):
    return {"tenant_id": tenant_id, "processed": True, "data": data}


@celery_app.task(name="send_invitation_email")
def send_invitation_email_task(
    to_email: str,
    tenant_name: str,
    invited_by: str,
    invitation_token: str,
    role_name: Optional[str] = None,
):
    asyncio.run(
        email_service.send_invitation_email(
            to_email=to_email,
            tenant_name=tenant_name,
            invited_by=invited_by,
            invitation_token=invitation_token,
            role_name=role_name,
        )
    )


@celery_app.task(name="send_welcome_email")
def send_welcome_email_task(
    to_email: str,
    username: str,
    tenant_name: str,
):
    asyncio.run(
        email_service.send_welcome_email(
            to_email=to_email,
            username=username,
            tenant_name=tenant_name,
        )
    )


@celery_app.task(name="send_password_reset_email")
def send_password_reset_email_task(
    to_email: str,
    username: str,
    reset_token: str,
):
    asyncio.run(
        email_service.send_password_reset_email(
            to_email=to_email,
            username=username,
            reset_token=reset_token,
        )
    )
