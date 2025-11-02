from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from typing import Optional
from uuid import UUID
from contextvars import ContextVar
from app.core.security import decode_token
from jose import JWTError


tenant_context: ContextVar[Optional[UUID]] = ContextVar("tenant_context", default=None)
user_context: ContextVar[Optional[UUID]] = ContextVar("user_context", default=None)
is_superadmin_context: ContextVar[bool] = ContextVar("is_superadmin_context", default=False)


def get_current_tenant_id() -> Optional[UUID]:
    return tenant_context.get()


def get_current_user_id() -> Optional[UUID]:
    return user_context.get()


def is_superadmin() -> bool:
    return is_superadmin_context.get()


class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        tenant_id = None
        user_id = None
        superadmin = False

        auth_header = request.headers.get("Authorization")

        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
            try:
                payload = decode_token(token)

                # Check if payload is not None before accessing it
                if payload:
                    user_id = UUID(payload.get("user_id")) if payload.get("user_id") else None
                    tenant_id = UUID(payload.get("tenant_id")) if payload.get("tenant_id") else None
                    superadmin = payload.get("is_superadmin", False)
                else:
                    # Token is invalid or expired
                    pass

            except (JWTError, ValueError, AttributeError) as e:
                # Token decode failed or invalid UUID
                print(f"Token validation error in middleware: {e}")
                pass

        # Set context variables
        tenant_context.set(tenant_id)
        user_context.set(user_id)
        is_superadmin_context.set(superadmin)

        response = await call_next(request)
        return response
