from .celery_app import celery_app
from typing import Dict, Any
import asyncio
from uuid import UUID


@celery_app.task(name="send_notification")
def send_notification(tenant_id: str, user_id: str, message: str):
    return {"tenant_id": tenant_id, "user_id": user_id, "message": message, "status": "sent"}


@celery_app.task(name="process_data")
def process_data(tenant_id: str, data: Dict[str, Any]):
    return {"tenant_id": tenant_id, "processed": True, "data": data}
