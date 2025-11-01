from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_current_tenant
from app.services import RoleService
from app.models import User, Tenant
from app.middleware import is_superadmin


class PermissionChecker:
    def __init__(self, required_permissions: List[str]):
        self.required_permissions = required_permissions

    async def __call__(
        self,
        current_user: User = Depends(get_current_user),
        current_tenant: Tenant = Depends(get_current_tenant),
        session: AsyncSession = Depends(get_session),
    ):
        if is_superadmin():
            return True

        role_service = RoleService(session)
        user_permissions = await role_service.get_user_permissions(
            current_user.id, current_tenant.id
        )

        user_permission_names = {perm.name for perm in user_permissions}

        for required_permission in self.required_permissions:
            if required_permission not in user_permission_names:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required permission: {required_permission}",
                )

        return True


def require_permissions(permissions: List[str]):
    return PermissionChecker(permissions)
