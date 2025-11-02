from fastapi import APIRouter, Depends, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import (
    get_current_user,
    get_current_tenant,
    get_advanced_permission_service,
)
from app.schemas import (
    ResourcePermissionGrant,
    ResourcePermissionRevoke,
    ResourcePermissionCheck,
    PermissionContextResponse,
)
from app.services import AdvancedPermissionService
from app.models import User, Tenant


router = APIRouter(prefix="/advanced-permissions", tags=["Advanced Permissions"])


def get_client_ip(request: Request) -> str:
    """Get client IP from request"""
    if forwarded := request.headers.get("X-Forwarded-For"):
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post(
    "/grant", response_model=PermissionContextResponse, status_code=status.HTTP_201_CREATED
)
async def grant_resource_permission(
    request: Request,
    grant_data: ResourcePermissionGrant,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    adv_perm_service: AdvancedPermissionService = Depends(get_advanced_permission_service),
):
    """Grant a user permission for a specific resource"""
    ip_address = get_client_ip(request)

    return await adv_perm_service.grant_resource_permission(
        tenant_id=current_tenant.id,
        user_id=grant_data.user_id,
        resource_type=grant_data.resource_type,
        permission=grant_data.permission,
        resource_id=grant_data.resource_id,
        conditions=grant_data.conditions,
        expires_at=grant_data.expires_at,
        granted_by_user_id=current_user.id,
        ip_address=ip_address,
    )


@router.post("/revoke", response_model=PermissionContextResponse)
async def revoke_resource_permission(
    request: Request,
    revoke_data: ResourcePermissionRevoke,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    adv_perm_service: AdvancedPermissionService = Depends(get_advanced_permission_service),
):
    """Revoke a user's permission for a specific resource"""
    ip_address = get_client_ip(request)

    return await adv_perm_service.revoke_resource_permission(
        tenant_id=current_tenant.id,
        user_id=revoke_data.user_id,
        resource_type=revoke_data.resource_type,
        permission=revoke_data.permission,
        resource_id=revoke_data.resource_id,
        revoked_by_user_id=current_user.id,
        ip_address=ip_address,
    )


@router.post("/check")
async def check_resource_permission(
    check_data: ResourcePermissionCheck,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    adv_perm_service: AdvancedPermissionService = Depends(get_advanced_permission_service),
):
    """Check if current user has permission for a resource"""
    has_permission = await adv_perm_service.check_resource_permission(
        tenant_id=current_tenant.id,
        user_id=current_user.id,
        resource_type=check_data.resource_type,
        permission=check_data.permission,
        resource_id=check_data.resource_id,
        context=check_data.context,
    )

    return {"has_permission": has_permission}


@router.get("/user/{user_id}", response_model=List[PermissionContextResponse])
async def get_user_resource_permissions(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    adv_perm_service: AdvancedPermissionService = Depends(get_advanced_permission_service),
):
    """Get all resource permissions for a user"""
    return await adv_perm_service.list_user_resource_permissions(
        tenant_id=current_tenant.id,
        user_id=user_id,
        requesting_user_id=current_user.id,
    )


@router.get("/resource/{resource_type}/{resource_id}")
async def get_user_permissions_for_resource(
    resource_type: str,
    resource_id: str,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    adv_perm_service: AdvancedPermissionService = Depends(get_advanced_permission_service),
):
    """Get all permissions current user has for a specific resource"""
    permissions = await adv_perm_service.get_user_permissions_for_resource(
        tenant_id=current_tenant.id,
        user_id=current_user.id,
        resource_type=resource_type,
        resource_id=resource_id,
    )

    return {"permissions": permissions}
