from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import require_superadmin
from app.schemas import PermissionCreate, PermissionResponse
from app.services import PermissionService
from app.models import User


router = APIRouter(prefix="/permissions", tags=["Permissions"])


@router.post("", response_model=PermissionResponse, status_code=status.HTTP_201_CREATED)
async def create_permission(
    permission_data: PermissionCreate,
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    permission_service = PermissionService(session)
    return await permission_service.create_permission(permission_data)


@router.get("", response_model=List[PermissionResponse])
async def list_permissions(
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    permission_service = PermissionService(session)
    return await permission_service.list_permissions()


@router.get("/{permission_id}", response_model=PermissionResponse)
async def get_permission(
    permission_id: UUID,
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    permission_service = PermissionService(session)
    return await permission_service.get_permission(permission_id)


@router.delete("/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_permission(
    permission_id: UUID,
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    permission_service = PermissionService(session)
    await permission_service.delete_permission(permission_id)
