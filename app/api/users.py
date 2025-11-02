from fastapi import APIRouter, Depends, Query, status
from typing import List, Optional
from uuid import UUID
from app.core.dependencies import (
    get_current_user,
    get_current_tenant,
    require_superadmin,
    get_user_service,
    get_auth_service,
)
from app.schemas import UserResponse, UserUpdate, RoleResponse
from app.services import UserService, AuthService
from app.models import User, Tenant


router = APIRouter(prefix="/users", tags=["User Management"])


@router.get("", response_model=List[UserResponse])
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_user),
    current_tenant: Optional[Tenant] = Depends(get_current_tenant),
    user_service: UserService = Depends(get_user_service),
):
    """List users in current tenant"""
    return await user_service.list_users(
        tenant_id=current_tenant.id if current_tenant else None,
        skip=skip,
        limit=limit,
        current_user_id=current_user.id,
    )


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
):
    """Get user by ID"""
    return await user_service.get_user(user_id)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID,
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    current_tenant: Optional[Tenant] = Depends(get_current_tenant),
    user_service: UserService = Depends(get_user_service),
):
    """Update user (only own profile or superadmin)"""
    if user_id != current_user.id and not current_user.is_superadmin:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to update this user"
        )

    return await user_service.update_user(
        user_id=user_id,
        user_data=user_data,
        current_user_id=current_user.id,
        tenant_id=current_tenant.id if current_tenant else None,
    )


@router.post("/{user_id}/deactivate", response_model=UserResponse)
async def deactivate_user(
    user_id: UUID,
    current_user: User = Depends(require_superadmin),
    auth_service: AuthService = Depends(get_auth_service),
):
    """Deactivate user (superadmin only)"""
    return await auth_service.deactivate_user(user_id)


@router.post("/{user_id}/activate", response_model=UserResponse)
async def activate_user(
    user_id: UUID,
    current_user: User = Depends(require_superadmin),
    auth_service: AuthService = Depends(get_auth_service),
):
    """Activate user (superadmin only)"""
    return await auth_service.activate_user(user_id)


@router.post("/{user_id}/roles/{role_id}")
async def assign_role(
    user_id: UUID,
    role_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    user_service: UserService = Depends(get_user_service),
):
    """Assign role to user in current tenant"""
    await user_service.assign_role_to_user(
        user_id=user_id,
        tenant_id=current_tenant.id,
        role_id=role_id,
        current_user_id=current_user.id,
    )
    return {"message": "Role assigned successfully"}


@router.delete("/{user_id}/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_role(
    user_id: UUID,
    role_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    user_service: UserService = Depends(get_user_service),
):
    """Remove role from user in current tenant"""
    await user_service.remove_role_from_user(
        user_id=user_id,
        tenant_id=current_tenant.id,
        role_id=role_id,
        current_user_id=current_user.id,
    )


@router.get("/{user_id}/roles", response_model=List[RoleResponse])
async def get_user_roles(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    user_service: UserService = Depends(get_user_service),
):
    """Get user's roles in current tenant"""
    return await user_service.get_user_roles(
        user_id=user_id,
        tenant_id=current_tenant.id,
        current_user_id=current_user.id,
    )
