from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from uuid import UUID
from app.core.database import get_session
from app.core.security import decode_token
from app.services import AdvancedPermissionService
from app.models import User, Tenant
from app.middleware import get_current_tenant_id, get_current_user_id, is_superadmin
from jose import JWTError


security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_session),
) -> User:
    token = credentials.credentials

    try:
        payload = decode_token(token)
        user_id = payload.get("user_id")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
            )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    result = await session.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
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
    session: AsyncSession = Depends(get_session),
) -> Optional[Tenant]:
    tenant_id = get_current_tenant_id()

    if tenant_id is None:
        if is_superadmin():
            return None
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenant context available",
        )

    result = await session.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()

    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    if not tenant.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant is not active",
        )

    return tenant


async def require_superadmin(
    current_user: User = Depends(get_current_user),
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
