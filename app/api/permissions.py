from fastapi import APIRouter, Depends, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import require_superadmin, get_permission_service
from app.schemas import PermissionCreate, PermissionResponse
from app.services import PermissionService
from app.models import User


router = APIRouter(prefix="/permissions", tags=["Permissions"])


def get_client_ip(request: Request) -> str:
    """Get client IP from request"""
    if forwarded := request.headers.get("X-Forwarded-For"):
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("", response_model=PermissionResponse, status_code=status.HTTP_201_CREATED)
async def create_permission(
    request: Request,
    permission_data: PermissionCreate,
    current_user: User = Depends(require_superadmin),
    permission_service: PermissionService = Depends(get_permission_service),
):
    """Create a new permission (superadmin only)"""
    ip_address = get_client_ip(request)
    return await permission_service.create_permission(
        permission_data,
        current_user.id,
        ip_address,
    )


@router.get("", response_model=List[PermissionResponse])
async def list_permissions(
    current_user: User = Depends(require_superadmin),
    permission_service: PermissionService = Depends(get_permission_service),
):
    """List all permissions (superadmin only)"""
    return await permission_service.list_permissions(current_user.id)


@router.get("/{permission_id}", response_model=PermissionResponse)
async def get_permission(
    permission_id: UUID,
    current_user: User = Depends(require_superadmin),
    permission_service: PermissionService = Depends(get_permission_service),
):
    """Get a specific permission (superadmin only)"""
    return await permission_service.get_permission(permission_id, current_user.id)


@router.delete("/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_permission(
    request: Request,
    permission_id: UUID,
    current_user: User = Depends(require_superadmin),
    permission_service: PermissionService = Depends(get_permission_service),
):
    """Delete a permission (superadmin only)"""
    ip_address = get_client_ip(request)
    await permission_service.delete_permission(permission_id, current_user.id, ip_address)
