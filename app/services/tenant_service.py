from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from fastapi import HTTPException, status
from typing import List, Optional
from uuid import UUID
from app.models import Tenant, UserTenantRole, File, User
from app.schemas import TenantCreate, TenantUpdate, TenantStats


class TenantService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_tenant(self, tenant_data: TenantCreate, owner_id: UUID) -> Tenant:
        # Check if slug already exists
        result = await self.session.execute(select(Tenant).where(Tenant.slug == tenant_data.slug))
        existing = result.scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tenant with this slug already exists",
            )

        tenant = Tenant(**tenant_data.model_dump())
        self.session.add(tenant)
        await self.session.commit()
        await self.session.refresh(tenant)

        # Add owner as admin
        user_tenant_role = UserTenantRole(
            user_id=owner_id,
            tenant_id=tenant.id,
        )
        self.session.add(user_tenant_role)
        await self.session.commit()

        return tenant

    async def get_tenant(self, tenant_id: UUID) -> Tenant:
        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()

        if not tenant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tenant not found",
            )

        return tenant

    async def list_tenants(self, skip: int = 0, limit: int = 100) -> List[Tenant]:
        result = await self.session.execute(select(Tenant).offset(skip).limit(limit))
        return list(result.scalars().all())

    async def update_tenant(self, tenant_id: UUID, tenant_data: TenantUpdate) -> Tenant:
        tenant = await self.get_tenant(tenant_id)

        for key, value in tenant_data.model_dump(exclude_unset=True).items():
            setattr(tenant, key, value)

        await self.session.commit()
        await self.session.refresh(tenant)

        return tenant

    async def delete_tenant(self, tenant_id: UUID):
        tenant = await self.get_tenant(tenant_id)
        await self.session.delete(tenant)
        await self.session.commit()

    async def get_tenant_stats(self, tenant_id: UUID) -> TenantStats:
        """Get tenant usage statistics"""
        tenant = await self.get_tenant(tenant_id)

        # Count users
        user_count_query = select(func.count(UserTenantRole.user_id)).where(
            UserTenantRole.tenant_id == tenant_id
        )
        user_count_result = await self.session.execute(user_count_query)
        total_users = user_count_result.scalar_one()

        # Count files
        file_count_query = select(func.count(File.id)).where(File.tenant_id == tenant_id)
        file_count_result = await self.session.execute(file_count_query)
        total_files = file_count_result.scalar_one()

        # Calculate storage
        storage_query = select(func.coalesce(func.sum(File.file_size), 0)).where(
            File.tenant_id == tenant_id
        )
        storage_result = await self.session.execute(storage_query)
        storage_used_bytes = storage_result.scalar_one()
        storage_used_gb = round(storage_used_bytes / (1024**3), 2)

        storage_limit_gb = tenant.max_storage_gb or 10
        storage_percentage = (
            round((storage_used_gb / storage_limit_gb) * 100, 1) if storage_limit_gb > 0 else 0
        )

        user_limit = tenant.max_users or 100
        user_percentage = round((total_users / user_limit) * 100, 1) if user_limit > 0 else 0

        return TenantStats(
            total_users=total_users,
            total_files=total_files,
            storage_used_bytes=storage_used_bytes,
            storage_used_gb=storage_used_gb,
            storage_limit_gb=storage_limit_gb,
            storage_percentage=storage_percentage,
            user_limit=user_limit,
            user_percentage=user_percentage,
        )

    async def add_user_to_tenant(self, tenant_id: UUID, user_id: UUID):
        # Check if already exists
        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.user_id == user_id,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User already belongs to this tenant",
            )

        user_tenant_role = UserTenantRole(
            user_id=user_id,
            tenant_id=tenant_id,
        )
        self.session.add(user_tenant_role)
        await self.session.commit()

    async def remove_user_from_tenant(self, tenant_id: UUID, user_id: UUID):
        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.user_id == user_id,
            )
        )
        user_tenant_role = result.scalar_one_or_none()

        if not user_tenant_role:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found in this tenant",
            )

        await self.session.delete(user_tenant_role)
        await self.session.commit()

    async def get_tenant_users(self, tenant_id: UUID) -> List[User]:
        result = await self.session.execute(
            select(User).join(UserTenantRole).where(UserTenantRole.tenant_id == tenant_id)
        )
        return list(result.scalars().all())
