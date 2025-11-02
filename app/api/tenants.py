from fastapi import APIRouter, Depends, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import (
    get_current_user,
    get_current_tenant,
    require_superadmin,
    get_tenant_service,
)
from app.schemas import TenantCreate, TenantUpdate, TenantResponse, UserResponse, TenantStats
from app.services import TenantService
from app.models import User, Tenant


router = APIRouter(prefix="/tenants", tags=["Tenants"])


def get_client_ip(request: Request) -> str:
    """Get client IP from request"""
    if forwarded := request.headers.get("X-Forwarded-For"):
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    request: Request,
    tenant_data: TenantCreate,
    current_user: User = Depends(get_current_user),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """Create a new tenant"""
    ip_address = get_client_ip(request)
    return await tenant_service.create_tenant(tenant_data, current_user.id, ip_address)


@router.get("", response_model=List[TenantResponse])
async def list_tenants(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_superadmin),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """List all tenants (superadmin only)"""
    return await tenant_service.list_tenants(skip, limit, current_user.id)


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: UUID,
    current_user: User = Depends(get_current_user),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """Get tenant information"""
    return await tenant_service.get_tenant(tenant_id, current_user.id)


@router.get("/{tenant_id}/stats", response_model=TenantStats)
async def get_tenant_stats(
    tenant_id: UUID,
    current_user: User = Depends(get_current_user),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """Get tenant usage statistics"""
    return await tenant_service.get_tenant_stats(tenant_id, current_user.id)


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    request: Request,
    tenant_id: UUID,
    tenant_data: TenantUpdate,
    current_user: User = Depends(get_current_user),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """Update tenant information"""
    ip_address = get_client_ip(request)
    return await tenant_service.update_tenant(tenant_id, tenant_data, current_user.id, ip_address)


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenant(
    request: Request,
    tenant_id: UUID,
    current_user: User = Depends(require_superadmin),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """Delete a tenant (superadmin only)"""
    ip_address = get_client_ip(request)
    await tenant_service.delete_tenant(tenant_id, current_user.id, ip_address)


@router.post("/{tenant_id}/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def add_user_to_tenant(
    request: Request,
    tenant_id: UUID,
    user_id: UUID,
    current_user: User = Depends(require_superadmin),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """Add a user to a tenant (superadmin only)"""
    ip_address = get_client_ip(request)
    await tenant_service.add_user_to_tenant(tenant_id, user_id, current_user.id, ip_address)


@router.delete("/{tenant_id}/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_user_from_tenant(
    request: Request,
    tenant_id: UUID,
    user_id: UUID,
    current_user: User = Depends(require_superadmin),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """Remove a user from a tenant (superadmin only)"""
    ip_address = get_client_ip(request)
    await tenant_service.remove_user_from_tenant(tenant_id, user_id, current_user.id, ip_address)


@router.get("/{tenant_id}/users", response_model=List[UserResponse])
async def get_tenant_users(
    tenant_id: UUID,
    current_user: User = Depends(get_current_user),
    tenant_service: TenantService = Depends(get_tenant_service),
):
    """Get all users in a tenant"""
    return await tenant_service.get_tenant_users(tenant_id, current_user.id)
