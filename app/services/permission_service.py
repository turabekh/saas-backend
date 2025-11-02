from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List
from uuid import UUID
from app.models import Permission
from app.schemas import PermissionCreate


class PermissionService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_permission(self, permission_data: PermissionCreate) -> Permission:
        result = await self.session.execute(
            select(Permission).where(Permission.name == permission_data.name)
        )

        existing = result.scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Permission already exists",
            )

        permission = Permission(**permission_data.model_dump())

        self.session.add(permission)
        await self.session.commit()
        await self.session.refresh(permission)

        return permission

    async def get_permission(self, permission_id: UUID) -> Permission:
        result = await self.session.execute(
            select(Permission).where(Permission.id == permission_id)
        )
        permission = result.scalar_one_or_none()

        if not permission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Permission not found",
            )

        return permission

    async def list_permissions(self) -> List[Permission]:
        result = await self.session.execute(select(Permission))
        return list(result.scalars().all())

    async def delete_permission(self, permission_id: UUID):
        permission = await self.get_permission(permission_id)
        await self.session.delete(permission)
        await self.session.commit()
