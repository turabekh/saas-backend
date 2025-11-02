from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List, Optional
from uuid import UUID
from app.models import User, UserTenant, Tenant, Role, UserTenantRole
from app.schemas import UserUpdate


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_user(self, user_id: UUID) -> User:
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        return user

    async def list_users(
        self,
        tenant_id: Optional[UUID] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[User]:
        if tenant_id:
            result = await self.session.execute(
                select(User)
                .join(UserTenant)
                .where(UserTenant.tenant_id == tenant_id, UserTenant.is_active == True)
                .offset(skip)
                .limit(limit)
            )
        else:
            result = await self.session.execute(select(User).offset(skip).limit(limit))

        return list(result.scalars().all())

    async def update_user(self, user_id: UUID, user_data: UserUpdate) -> User:
        user = await self.get_user(user_id)

        if user_data.email:
            user.email = user_data.email
        if user_data.username:
            user.username = user_data.username

        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def assign_role_to_user(
        self,
        user_id: UUID,
        tenant_id: UUID,
        role_id: UUID,
    ) -> UserTenantRole:
        # Check if user is in tenant
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.user_id == user_id,
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
            )
        )

        if not result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User is not a member of this tenant"
            )

        # Check if role exists
        result = await self.session.execute(
            select(Role).where(Role.id == role_id, Role.tenant_id == tenant_id)
        )

        if not result.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

        # Check if already assigned
        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.role_id == role_id,
            )
        )

        existing = result.scalar_one_or_none()
        if existing:
            return existing

        # Assign role
        user_role = UserTenantRole(
            user_id=user_id,
            tenant_id=tenant_id,
            role_id=role_id,
        )

        self.session.add(user_role)
        await self.session.commit()
        await self.session.refresh(user_role)

        return user_role

    async def remove_role_from_user(
        self,
        user_id: UUID,
        tenant_id: UUID,
        role_id: UUID,
    ):
        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.role_id == role_id,
            )
        )

        user_role = result.scalar_one_or_none()

        if not user_role:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Role assignment not found"
            )

        await self.session.delete(user_role)
        await self.session.commit()

    async def get_user_roles(self, user_id: UUID, tenant_id: UUID) -> List[Role]:
        result = await self.session.execute(
            select(Role)
            .join(UserTenantRole)
            .where(UserTenantRole.user_id == user_id, UserTenantRole.tenant_id == tenant_id)
        )

        return list(result.scalars().all())
