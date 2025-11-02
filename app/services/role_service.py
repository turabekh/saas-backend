from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List, Optional, TYPE_CHECKING
from uuid import UUID
from app.models import Role, RolePermission, Permission, UserTenantRole, User, Tenant
from app.schemas import RoleCreate, RoleUpdate
from app.services.base_service import BaseService

if TYPE_CHECKING:
    from app.services.audit_service import AuditService
    from app.services.notification_service import NotificationService


class RoleService(BaseService):
    """Role service with dependency injection for audit and notification services"""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: Optional["AuditService"] = None,
        notification_service: Optional["NotificationService"] = None,
    ):
        super().__init__(session, audit_service, notification_service)

    async def create_role(
        self,
        tenant_id: UUID,
        role_data: RoleCreate,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> Role:
        """Create a new role"""

        # Create role
        role = Role(
            tenant_id=tenant_id,
            name=role_data.name,
            description=role_data.description,
        )

        self.session.add(role)
        await self.session.flush()

        # Assign permissions
        for permission_id in role_data.permission_ids:
            role_permission = RolePermission(
                role_id=role.id,
                permission_id=permission_id,
            )
            self.session.add(role_permission)

        await self.session.commit()
        await self.session.refresh(role)

        # Get tenant info
        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()

        # Log audit
        await self.log_audit(
            action="create",
            resource_type="role",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            resource_id=str(role.id),
            details=f"Created role '{role.name}' with {len(role_data.permission_ids)} permissions in {tenant.name if tenant else tenant_id}",
            ip_address=ip_address,
        )

        return role

    async def get_role(
        self,
        role_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> Role:
        """Get a role by ID"""

        result = await self.session.execute(select(Role).where(Role.id == role_id))
        role = result.scalar_one_or_none()

        if not role:
            await self.log_audit(
                action="get",
                resource_type="role",
                status="failed",
                user_id=user_id,
                details=f"Role {role_id} not found",
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found",
            )

        return role

    async def list_tenant_roles(
        self,
        tenant_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> List[Role]:
        """List all roles for a tenant"""

        result = await self.session.execute(select(Role).where(Role.tenant_id == tenant_id))
        roles = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="list",
            resource_type="role",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            details=f"Listed {len(roles)} roles",
        )

        return roles

    async def update_role(
        self,
        role_id: UUID,
        role_data: RoleUpdate,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> Role:
        """Update a role"""

        role = await self.get_role(role_id, user_id)

        # Store changes for audit
        changes = []

        if role_data.name is not None and role_data.name != role.name:
            changes.append(f"name: {role.name} → {role_data.name}")
            role.name = role_data.name

        if role_data.description is not None and role_data.description != role.description:
            changes.append(f"description: {role.description} → {role_data.description}")
            role.description = role_data.description

        # Update permissions if provided
        if role_data.permission_ids is not None:
            # Get current permissions
            result = await self.session.execute(
                select(RolePermission).where(RolePermission.role_id == role_id)
            )
            existing_perms = list(result.scalars().all())

            # Delete existing permissions
            for perm in existing_perms:
                await self.session.delete(perm)

            # Add new permissions
            for permission_id in role_data.permission_ids:
                role_permission = RolePermission(
                    role_id=role.id,
                    permission_id=permission_id,
                )
                self.session.add(role_permission)

            changes.append(f"permissions updated: {len(role_data.permission_ids)} permissions")

        await self.session.commit()
        await self.session.refresh(role)

        # Log audit
        await self.log_audit(
            action="update",
            resource_type="role",
            status="success",
            tenant_id=role.tenant_id,
            user_id=user_id,
            resource_id=str(role_id),
            details=(
                f"Updated role '{role.name}': {', '.join(changes)}"
                if changes
                else f"Updated role '{role.name}'"
            ),
            ip_address=ip_address,
        )

        # Notify users with this role about permission changes
        if role_data.permission_ids is not None:
            # Get all users with this role
            result = await self.session.execute(
                select(User).join(UserTenantRole).where(UserTenantRole.role_id == role_id)
            )
            users = list(result.scalars().all())

            for user in users:
                await self.send_notification(
                    user_id=user.id,
                    tenant_id=role.tenant_id,
                    type="role_updated",
                    title="Role Permissions Updated",
                    message=f"The '{role.name}' role has been updated with new permissions",
                    action_url="/profile",
                    action_label="View Profile",
                    priority="normal",
                )

        return role

    async def delete_role(
        self,
        role_id: UUID,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """Delete a role"""

        role = await self.get_role(role_id, user_id)
        role_name = role.name
        tenant_id = role.tenant_id

        # Get users with this role before deletion
        result = await self.session.execute(
            select(User).join(UserTenantRole).where(UserTenantRole.role_id == role_id)
        )
        affected_users = list(result.scalars().all())

        # Delete role
        await self.session.delete(role)
        await self.session.commit()

        # Log audit
        await self.log_audit(
            action="delete",
            resource_type="role",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            resource_id=str(role_id),
            details=f"Deleted role '{role_name}', affected {len(affected_users)} users",
            ip_address=ip_address,
        )

        # Notify affected users
        for user in affected_users:
            await self.send_notification(
                user_id=user.id,
                tenant_id=tenant_id,
                type="role_deleted",
                title="Role Removed",
                message=f"The '{role_name}' role has been deleted and removed from your account",
                action_url="/profile",
                action_label="View Profile",
                priority="high",
            )

    async def get_role_permissions(
        self,
        role_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> List[Permission]:
        """Get all permissions for a role"""

        result = await self.session.execute(
            select(Permission)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
        permissions = list(result.scalars().all())

        # Log audit
        role = await self.get_role(role_id)
        await self.log_audit(
            action="get_permissions",
            resource_type="role",
            status="success",
            tenant_id=role.tenant_id,
            user_id=user_id,
            resource_id=str(role_id),
            details=f"Retrieved {len(permissions)} permissions for role '{role.name}'",
        )

        return permissions

    async def assign_role_to_user(
        self,
        user_id: UUID,
        tenant_id: UUID,
        role_id: UUID,
        assigned_by_user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """Assign a role to a user"""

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
            return

        # Assign role
        user_tenant_role = UserTenantRole(
            user_id=user_id,
            tenant_id=tenant_id,
            role_id=role_id,
        )

        self.session.add(user_tenant_role)
        await self.session.commit()

        # Get user, role, and tenant info
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        role = await self.get_role(role_id)

        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()

        # Log audit
        await self.log_audit(
            action="assign_role",
            resource_type="role",
            status="success",
            tenant_id=tenant_id,
            user_id=assigned_by_user_id,
            resource_id=str(role_id),
            details=f"Assigned role '{role.name}' to user {user.username if user else user_id}",
            ip_address=ip_address,
        )

        # Notify user
        if user:
            await self.send_notification(
                user_id=user_id,
                tenant_id=tenant_id,
                type="role_assigned",
                title="Role Assigned",
                message=f"You have been assigned the role '{role.name}' in {tenant.name if tenant else 'the organization'}",
                action_url="/profile",
                action_label="View Profile",
                priority="normal",
            )

    async def remove_role_from_user(
        self,
        user_id: UUID,
        tenant_id: UUID,
        role_id: UUID,
        removed_by_user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """Remove a role from a user"""

        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.role_id == role_id,
            )
        )
        user_tenant_role = result.scalar_one_or_none()

        if not user_tenant_role:
            return

        # Get info before deletion
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        role = await self.get_role(role_id)

        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()

        # Remove role
        await self.session.delete(user_tenant_role)
        await self.session.commit()

        # Log audit
        await self.log_audit(
            action="remove_role",
            resource_type="role",
            status="success",
            tenant_id=tenant_id,
            user_id=removed_by_user_id,
            resource_id=str(role_id),
            details=f"Removed role '{role.name}' from user {user.username if user else user_id}",
            ip_address=ip_address,
        )

        # Notify user
        if user:
            await self.send_notification(
                user_id=user_id,
                tenant_id=tenant_id,
                type="role_removed",
                title="Role Removed",
                message=f"The role '{role.name}' has been removed from your account in {tenant.name if tenant else 'the organization'}",
                action_url="/profile",
                action_label="View Profile",
                priority="high",
            )

    async def get_user_roles(
        self,
        user_id: UUID,
        tenant_id: UUID,
        requesting_user_id: Optional[UUID] = None,
    ) -> List[Role]:
        """Get all roles for a user in a tenant"""

        result = await self.session.execute(
            select(Role)
            .join(UserTenantRole, UserTenantRole.role_id == Role.id)
            .where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
            )
        )
        roles = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="get_user_roles",
            resource_type="role",
            status="success",
            tenant_id=tenant_id,
            user_id=requesting_user_id,
            details=f"Retrieved {len(roles)} roles for user {user_id}",
        )

        return roles

    async def get_user_permissions(
        self,
        user_id: UUID,
        tenant_id: UUID,
        requesting_user_id: Optional[UUID] = None,
    ) -> List[Permission]:
        """Get all permissions for a user in a tenant (via roles)"""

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
        permissions = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="get_user_permissions",
            resource_type="role",
            status="success",
            tenant_id=tenant_id,
            user_id=requesting_user_id,
            details=f"Retrieved {len(permissions)} permissions for user {user_id}",
        )

        return permissions
