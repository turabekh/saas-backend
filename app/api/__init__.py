from .auth import router as auth_router
from .websocket import router as websocket_router
from .tenants import router as tenants_router
from .permissions import router as permissions_router
from .roles import router as roles_router
from .audit import router as audit_router
from .invitations import router as invitations_router
from .files import router as files_router
from .advanced_permissions import router as advanced_permissions_router
from .users import router as users_router
from .dashboard import router as dashboard_router
from .notifications import router as notifications_router

__all__ = [
    "auth_router",
    "websocket_router",
    "tenants_router",
    "permissions_router",
    "roles_router",
    "audit_router",
    "invitations_router",
    "files_router",
    "advanced_permissions_router",
    "users_router",
    "dashboard_router",
    "notifications_router",
]
