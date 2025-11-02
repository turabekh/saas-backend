from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_current_tenant, require_superadmin
from app.schemas import TenantCreate, TenantUpdate, TenantResponse, UserResponse, TenantStats
from app.services import TenantService
from app.models import User, Tenant


router = APIRouter(prefix="/tenants", tags=["Tenants"])


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    tenant_data: TenantCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    tenant_service = TenantService(session)
    return await tenant_service.create_tenant(tenant_data, current_user.id)


@router.get("", response_model=List[TenantResponse])
async def list_tenants(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    tenant_service = TenantService(session)
    return await tenant_service.list_tenants(skip, limit)


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    tenant_service = TenantService(session)
    return await tenant_service.get_tenant(tenant_id)


@router.get("/{tenant_id}/stats", response_model=TenantStats)
async def get_tenant_stats(
    tenant_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get tenant usage statistics"""
    tenant_service = TenantService(session)
    return await tenant_service.get_tenant_stats(tenant_id)


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: UUID,
    tenant_data: TenantUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    tenant_service = TenantService(session)
    return await tenant_service.update_tenant(tenant_id, tenant_data)


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenant(
    tenant_id: UUID,
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    tenant_service = TenantService(session)
    await tenant_service.delete_tenant(tenant_id)


@router.post("/{tenant_id}/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def add_user_to_tenant(
    tenant_id: UUID,
    user_id: UUID,
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    tenant_service = TenantService(session)
    await tenant_service.add_user_to_tenant(tenant_id, user_id)


@router.delete("/{tenant_id}/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_user_from_tenant(
    tenant_id: UUID,
    user_id: UUID,
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    tenant_service = TenantService(session)
    await tenant_service.remove_user_from_tenant(tenant_id, user_id)


@router.get("/{tenant_id}/users", response_model=List[UserResponse])
async def get_tenant_users(
    tenant_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    tenant_service = TenantService(session)
    return await tenant_service.get_tenant_users(tenant_id)
