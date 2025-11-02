from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, Annotated
from uuid import UUID
from app.core.database import get_session
from app.core.security import decode_access_token
from app.services import AdvancedPermissionService
from app.models import User, Tenant
from app.services import (
    UserService,
    TenantService,
    RoleService,
    PermissionService,
    FileService,
    InvitationService,
    AuditService,
    NotificationService,
    AuthService,
    AdvancedPermissionService,
)


security = HTTPBearer()


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    token = credentials.credentials
    payload = decode_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials. Token may be expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("user_id") or payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )

    from sqlalchemy import select

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )
    return current_user


async def get_current_tenant(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Optional[Tenant]:
    """Get current tenant from token, returns None if no tenant context"""
    token = credentials.credentials
    payload = decode_access_token(token)

    if not payload:
        return None

    tenant_id = payload.get("tenant_id")
    if not tenant_id:
        return None

    from sqlalchemy import select

    result = await session.execute(select(Tenant).where(Tenant.id == tenant_id))
    return result.scalar_one_or_none()


async def require_superadmin(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    if not current_user.is_superadmin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superadmin access required",
        )
    return current_user


def require_resource_permission(
    resource_type: str,
    permission: str,
    resource_id_param: Optional[str] = None,
):
    """
    Dependency factory for checking resource-level permissions.

    Usage:
        @router.get("/posts/{post_id}")
        async def get_post(
            post_id: UUID,
            user: User = Depends(require_resource_permission("post", "read", "post_id"))
        ):
            ...
    """

    async def permission_checker(
        current_user: User = Depends(get_current_user),
        current_tenant: Tenant = Depends(get_current_tenant),
        session: AsyncSession = Depends(get_session),
        **path_params,
    ) -> User:
        if current_user.is_superadmin:
            return current_user

        resource_id = path_params.get(resource_id_param) if resource_id_param else None

        adv_perm_service = AdvancedPermissionService(session)
        has_permission = await adv_perm_service.check_resource_permission(
            tenant_id=current_tenant.id,
            user_id=current_user.id,
            resource_type=resource_type,
            permission=permission,
            resource_id=str(resource_id) if resource_id else None,
        )

        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{permission}' required for {resource_type}",
            )

        return current_user

    return permission_checker


async def require_tenant(
    current_tenant: Annotated[Optional[Tenant], Depends(get_current_tenant)],
) -> Tenant:
    """Require tenant context - raises 400 if no tenant in token"""
    if not current_tenant:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant context required. Please switch to a tenant first.",
        )
    return current_tenant


# Service Factory Functions with DI
def get_audit_service(
    session: AsyncSession = Depends(get_session),
) -> AuditService:
    """Get AuditService instance"""
    return AuditService(session)


def get_notification_service(
    session: AsyncSession = Depends(get_session),
) -> NotificationService:
    """Get NotificationService instance"""
    return NotificationService(session)


def get_user_service(
    session: AsyncSession = Depends(get_session),
    audit_service: AuditService = Depends(get_audit_service),
    notification_service: NotificationService = Depends(get_notification_service),
) -> UserService:
    """Get UserService instance with dependencies"""
    return UserService(session, audit_service, notification_service)


def get_tenant_service(
    session: AsyncSession = Depends(get_session),
    audit_service: AuditService = Depends(get_audit_service),
    notification_service: NotificationService = Depends(get_notification_service),
) -> TenantService:
    """Get TenantService instance with dependencies"""
    return TenantService(session, audit_service, notification_service)


def get_role_service(
    session: AsyncSession = Depends(get_session),
    audit_service: AuditService = Depends(get_audit_service),
    notification_service: NotificationService = Depends(get_notification_service),
) -> RoleService:
    """Get RoleService instance with dependencies"""
    return RoleService(session, audit_service, notification_service)


def get_permission_service(
    session: AsyncSession = Depends(get_session),
    audit_service: AuditService = Depends(get_audit_service),
) -> PermissionService:
    """Get PermissionService instance with dependencies"""
    return PermissionService(session, audit_service)


def get_file_service(
    session: AsyncSession = Depends(get_session),
    audit_service: AuditService = Depends(get_audit_service),
    notification_service: NotificationService = Depends(get_notification_service),
) -> FileService:
    """Get FileService instance with dependencies"""
    return FileService(session, audit_service, notification_service)


def get_invitation_service(
    session: AsyncSession = Depends(get_session),
    audit_service: AuditService = Depends(get_audit_service),
    notification_service: NotificationService = Depends(get_notification_service),
) -> InvitationService:
    """Get InvitationService instance with dependencies"""
    return InvitationService(session, audit_service, notification_service)


def get_auth_service(
    session: AsyncSession = Depends(get_session),
    audit_service: AuditService = Depends(get_audit_service),
    notification_service: NotificationService = Depends(get_notification_service),
) -> AuthService:
    """Get AuthService instance with dependencies"""
    return AuthService(session, audit_service, notification_service)


def get_advanced_permission_service(
    session: AsyncSession = Depends(get_session),
    audit_service: AuditService = Depends(get_audit_service),
) -> AdvancedPermissionService:
    """Get AdvancedPermissionService instance with dependencies"""
    return AdvancedPermissionService(session, audit_service)
