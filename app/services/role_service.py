from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List
from uuid import UUID
from app.models import Role, RolePermission, Permission, UserTenantRole
from app.schemas import RoleCreate, RoleUpdate


class RoleService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_role(self, tenant_id: UUID, role_data: RoleCreate) -> Role:
        role = Role(
            tenant_id=tenant_id,
            name=role_data.name,
            description=role_data.description,
        )

        self.session.add(role)
        await self.session.flush()

        for permission_id in role_data.permission_ids:
            role_permission = RolePermission(
                role_id=role.id,
                permission_id=permission_id,
            )
            self.session.add(role_permission)

        await self.session.commit()
        await self.session.refresh(role)

        return role

    async def get_role(self, role_id: UUID) -> Role:
        result = await self.session.execute(select(Role).where(Role.id == role_id))
        role = result.scalar_one_or_none()

        if not role:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found",
            )

        return role

    async def list_tenant_roles(self, tenant_id: UUID) -> List[Role]:
        result = await self.session.execute(select(Role).where(Role.tenant_id == tenant_id))
        return list(result.scalars().all())

    async def update_role(self, role_id: UUID, role_data: RoleUpdate) -> Role:
        role = await self.get_role(role_id)

        if role_data.name is not None:
            role.name = role_data.name
        if role_data.description is not None:
            role.description = role_data.description

        if role_data.permission_ids is not None:
            await self.session.execute(
                select(RolePermission).where(RolePermission.role_id == role_id)
            )
            result = await self.session.execute(
                select(RolePermission).where(RolePermission.role_id == role_id)
            )
            existing_perms = result.scalars().all()

            for perm in existing_perms:
                await self.session.delete(perm)

            for permission_id in role_data.permission_ids:
                role_permission = RolePermission(
                    role_id=role.id,
                    permission_id=permission_id,
                )
                self.session.add(role_permission)

        await self.session.commit()
        await self.session.refresh(role)

        return role

    async def delete_role(self, role_id: UUID):
        role = await self.get_role(role_id)
        await self.session.delete(role)
        await self.session.commit()

    async def get_role_permissions(self, role_id: UUID) -> List[Permission]:
        result = await self.session.execute(
            select(Permission)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
        return list(result.scalars().all())

    async def assign_role_to_user(self, user_id: UUID, tenant_id: UUID, role_id: UUID):
        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.role_id == role_id,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            return

        user_tenant_role = UserTenantRole(
            user_id=user_id,
            tenant_id=tenant_id,
            role_id=role_id,
        )

        self.session.add(user_tenant_role)
        await self.session.commit()

    async def remove_role_from_user(self, user_id: UUID, tenant_id: UUID, role_id: UUID):
        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.role_id == role_id,
            )
        )
        user_tenant_role = result.scalar_one_or_none()

        if user_tenant_role:
            await self.session.delete(user_tenant_role)
            await self.session.commit()

    async def get_user_roles(self, user_id: UUID, tenant_id: UUID) -> List[Role]:
        result = await self.session.execute(
            select(Role)
            .join(UserTenantRole, UserTenantRole.role_id == Role.id)
            .where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
            )
        )
        return list(result.scalars().all())

    async def get_user_permissions(self, user_id: UUID, tenant_id: UUID) -> List[Permission]:
        result = await self.session.execute(
            select(Permission)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(UserTenantRole, UserTenantRole.role_id == RolePermission.role_id)
            .where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
            )
            .distinct()
        )
        return list(result.scalars().all())
