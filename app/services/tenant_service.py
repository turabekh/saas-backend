from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List
from uuid import UUID
from app.models import Tenant, UserTenant, User
from app.schemas import TenantCreate, TenantUpdate


class TenantService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_tenant(self, tenant_data: TenantCreate, creator_id: UUID) -> Tenant:
        result = await self.session.execute(select(Tenant).where(Tenant.slug == tenant_data.slug))
        existing_tenant = result.scalar_one_or_none()

        if existing_tenant:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tenant with this slug already exists",
            )

        tenant = Tenant(
            name=tenant_data.name,
            slug=tenant_data.slug,
        )

        self.session.add(tenant)
        await self.session.flush()

        user_tenant = UserTenant(
            user_id=creator_id,
            tenant_id=tenant.id,
            is_active=True,
        )

        self.session.add(user_tenant)
        await self.session.commit()
        await self.session.refresh(tenant)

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

        update_data = tenant_data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(tenant, field, value)

        await self.session.commit()
        await self.session.refresh(tenant)

        return tenant

    async def delete_tenant(self, tenant_id: UUID):
        tenant = await self.get_tenant(tenant_id)
        tenant.is_active = False
        await self.session.commit()

    async def add_user_to_tenant(self, tenant_id: UUID, user_id: UUID):
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.tenant_id == tenant_id,
                UserTenant.user_id == user_id,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            if not existing.is_active:
                existing.is_active = True
                await self.session.commit()
            return

        user_tenant = UserTenant(
            user_id=user_id,
            tenant_id=tenant_id,
            is_active=True,
        )

        self.session.add(user_tenant)
        await self.session.commit()

    async def remove_user_from_tenant(self, tenant_id: UUID, user_id: UUID):
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.tenant_id == tenant_id,
                UserTenant.user_id == user_id,
            )
        )
        user_tenant = result.scalar_one_or_none()

        if user_tenant:
            user_tenant.is_active = False
            await self.session.commit()

    async def get_tenant_users(self, tenant_id: UUID) -> List[User]:
        result = await self.session.execute(
            select(User)
            .join(UserTenant, UserTenant.user_id == User.id)
            .where(UserTenant.tenant_id == tenant_id, UserTenant.is_active == True)
        )
        return list(result.scalars().all())
