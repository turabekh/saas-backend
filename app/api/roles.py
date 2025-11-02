from fastapi import APIRouter, Depends, status, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_current_tenant, get_role_service
from app.schemas import RoleCreate, RoleUpdate, RoleResponse, PermissionResponse
from app.services import RoleService
from app.models import User, Tenant


router = APIRouter(prefix="/roles", tags=["Roles"])


def get_client_ip(request: Request) -> str:
    """Get client IP from request"""
    if forwarded := request.headers.get("X-Forwarded-For"):
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("", response_model=RoleResponse, status_code=status.HTTP_201_CREATED)
async def create_role(
    request: Request,
    role_data: RoleCreate,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    role_service: RoleService = Depends(get_role_service),
):
    """Create a new role"""
    if current_tenant is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant context required"
        )

    ip_address = get_client_ip(request)
    return await role_service.create_role(
        current_tenant.id,
        role_data,
        current_user.id,
        ip_address,
    )


@router.get("", response_model=List[RoleResponse])
async def list_roles(
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    role_service: RoleService = Depends(get_role_service),
):
    """List all roles in current tenant"""
    if current_tenant is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant context required"
        )

    return await role_service.list_tenant_roles(current_tenant.id, current_user.id)


@router.get("/{role_id}", response_model=RoleResponse)
async def get_role(
    role_id: UUID,
    current_user: User = Depends(get_current_user),
    role_service: RoleService = Depends(get_role_service),
):
    """Get a specific role"""
    return await role_service.get_role(role_id, current_user.id)


@router.patch("/{role_id}", response_model=RoleResponse)
async def update_role(
    request: Request,
    role_id: UUID,
    role_data: RoleUpdate,
    current_user: User = Depends(get_current_user),
    role_service: RoleService = Depends(get_role_service),
):
    """Update a role"""
    ip_address = get_client_ip(request)
    return await role_service.update_role(role_id, role_data, current_user.id, ip_address)


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    request: Request,
    role_id: UUID,
    current_user: User = Depends(get_current_user),
    role_service: RoleService = Depends(get_role_service),
):
    """Delete a role"""
    ip_address = get_client_ip(request)
    await role_service.delete_role(role_id, current_user.id, ip_address)


@router.get("/{role_id}/permissions", response_model=List[PermissionResponse])
async def get_role_permissions(
    role_id: UUID,
    current_user: User = Depends(get_current_user),
    role_service: RoleService = Depends(get_role_service),
):
    """Get all permissions for a role"""
    return await role_service.get_role_permissions(role_id, current_user.id)


@router.post("/users/{user_id}/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def assign_role_to_user(
    request: Request,
    user_id: UUID,
    role_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    role_service: RoleService = Depends(get_role_service),
):
    """Assign a role to a user"""
    if current_tenant is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant context required"
        )

    ip_address = get_client_ip(request)
    await role_service.assign_role_to_user(
        user_id,
        current_tenant.id,
        role_id,
        current_user.id,
        ip_address,
    )


@router.delete("/users/{user_id}/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_role_from_user(
    request: Request,
    user_id: UUID,
    role_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    role_service: RoleService = Depends(get_role_service),
):
    """Remove a role from a user"""
    if current_tenant is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant context required"
        )

    ip_address = get_client_ip(request)
    await role_service.remove_role_from_user(
        user_id,
        current_tenant.id,
        role_id,
        current_user.id,
        ip_address,
    )
