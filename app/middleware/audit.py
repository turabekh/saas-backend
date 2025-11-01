from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.background import BackgroundTask
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.services import AuditService
from app.middleware import get_current_tenant_id, get_current_user_id


async def log_audit(
    action: str,
    resource_type: str,
    tenant_id,
    user_id,
    ip_address: str,
    user_agent: str,
):
    async with AsyncSessionLocal() as session:
        audit_service = AuditService(session)
        await audit_service.log(
            action=action,
            resource_type=resource_type,
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        if (
            settings.ENABLE_AUDIT
            and request.method in ["POST", "PUT", "PATCH", "DELETE"]
            and response.status_code < 400
        ):

            tenant_id = get_current_tenant_id()
            user_id = get_current_user_id()

            action = f"{request.method} {request.url.path}"
            resource_type = (
                request.url.path.split("/")[1]
                if len(request.url.path.split("/")) > 1
                else "unknown"
            )

            task = BackgroundTask(
                log_audit,
                action=action,
                resource_type=resource_type,
                tenant_id=tenant_id,
                user_id=user_id,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )
            response.background = task

        return response
