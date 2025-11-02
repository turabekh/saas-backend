from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List, Optional, TYPE_CHECKING
from uuid import UUID
from app.models import User, UserTenant, Tenant, Role, UserTenantRole
from app.schemas import UserUpdate
from app.services.base_service import BaseService

if TYPE_CHECKING:
    from app.services.audit_service import AuditService
    from app.services.notification_service import NotificationService


class UserService(BaseService):
    """User service with dependency injection for audit and notification services"""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: Optional["AuditService"] = None,
        notification_service: Optional["NotificationService"] = None,
    ):
        super().__init__(session, audit_service, notification_service)

    async def get_user(self, user_id: UUID) -> User:
        """Get a user by ID"""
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
        current_user_id: Optional[UUID] = None,
    ) -> List[User]:
        """List users, optionally filtered by tenant"""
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

        users = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="list",
            resource_type="user",
            status="success",
            tenant_id=tenant_id,
            user_id=current_user_id,
            details=f"Listed {len(users)} users",
        )

        return users

    async def update_user(
        self,
        user_id: UUID,
        user_data: UserUpdate,
        current_user_id: Optional[UUID] = None,
        tenant_id: Optional[UUID] = None,
    ) -> User:
        """Update user information"""
        user = await self.get_user(user_id)

        # Store old values for audit
        old_values = {
            "email": user.email,
            "username": user.username,
        }

        # Update fields
        if user_data.email:
            user.email = user_data.email
        if user_data.username:
            user.username = user_data.username

        await self.session.commit()
        await self.session.refresh(user)

        # Log audit
        changes = []
        if user_data.email and user_data.email != old_values["email"]:
            changes.append(f"email: {old_values['email']} → {user_data.email}")
        if user_data.username and user_data.username != old_values["username"]:
            changes.append(f"username: {old_values['username']} → {user_data.username}")

        await self.log_audit(
            action="update",
            resource_type="user",
            status="success",
            tenant_id=tenant_id,
            user_id=current_user_id,
            resource_id=str(user_id),
            details=f"Updated user: {', '.join(changes)}" if changes else "User updated",
        )

        # Send notification to the updated user if it's not themselves
        if current_user_id != user_id:
            await self.send_notification(
                user_id=user_id,
                tenant_id=tenant_id,
                type="profile_updated",
                title="Profile Updated",
                message=f"Your profile has been updated by an administrator",
                action_url="/profile",
                action_label="View Profile",
                priority="normal",
            )

        return user

    async def assign_role_to_user(
        self,
        user_id: UUID,
        tenant_id: UUID,
        role_id: UUID,
        current_user_id: Optional[UUID] = None,
    ) -> UserTenantRole:
        """Assign a role to a user in a tenant"""

        # Check if user is in tenant
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.user_id == user_id,
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
            )
        )

        if not result.scalar_one_or_none():
            await self.log_audit(
                action="assign_role",
                resource_type="user_role",
                status="failed",
                tenant_id=tenant_id,
                user_id=current_user_id,
                details=f"User {user_id} is not a member of tenant {tenant_id}",
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User is not a member of this tenant"
            )

        # Check if role exists
        role_result = await self.session.execute(
            select(Role).where(Role.id == role_id, Role.tenant_id == tenant_id)
        )
        role = role_result.scalar_one_or_none()

        if not role:
            await self.log_audit(
                action="assign_role",
                resource_type="user_role",
                status="failed",
                tenant_id=tenant_id,
                user_id=current_user_id,
                details=f"Role {role_id} not found in tenant {tenant_id}",
            )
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

        # Get user and tenant info for notifications
        user = await self.get_user(user_id)
        tenant_result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = tenant_result.scalar_one_or_none()

        # Log audit
        await self.log_audit(
            action="assign_role",
            resource_type="user_role",
            status="success",
            tenant_id=tenant_id,
            user_id=current_user_id,
            resource_id=str(user_role.id),
            details=f"Assigned role '{role.name}' to user '{user.username}' in tenant '{tenant.name if tenant else tenant_id}'",
        )

        # Send notification to the user
        await self.send_notification(
            user_id=user_id,
            tenant_id=tenant_id,
            type="role_assigned",
            title="Role Assigned",
            message=f"You have been assigned the role '{role.name}' in {tenant.name if tenant else 'the tenant'}",
            action_url="/profile",
            action_label="View Profile",
            priority="normal",
        )

        return user_role

    async def remove_role_from_user(
        self,
        user_id: UUID,
        tenant_id: UUID,
        role_id: UUID,
        current_user_id: Optional[UUID] = None,
    ):
        """Remove a role from a user in a tenant"""

        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.user_id == user_id,
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.role_id == role_id,
            )
        )

        user_role = result.scalar_one_or_none()

        if not user_role:
            await self.log_audit(
                action="remove_role",
                resource_type="user_role",
                status="failed",
                tenant_id=tenant_id,
                user_id=current_user_id,
                details=f"Role assignment not found for user {user_id}, role {role_id}",
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Role assignment not found"
            )

        # Get role and user info before deletion
        role_result = await self.session.execute(select(Role).where(Role.id == role_id))
        role = role_result.scalar_one_or_none()

        user = await self.get_user(user_id)

        tenant_result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = tenant_result.scalar_one_or_none()

        # Delete role assignment
        await self.session.delete(user_role)
        await self.session.commit()

        # Log audit
        await self.log_audit(
            action="remove_role",
            resource_type="user_role",
            status="success",
            tenant_id=tenant_id,
            user_id=current_user_id,
            resource_id=str(user_id),
            details=f"Removed role '{role.name if role else role_id}' from user '{user.username}'",
        )

        # Send notification to the user
        await self.send_notification(
            user_id=user_id,
            tenant_id=tenant_id,
            type="role_removed",
            title="Role Removed",
            message=f"The role '{role.name if role else 'Unknown'}' has been removed from your account in {tenant.name if tenant else 'the tenant'}",
            action_url="/profile",
            action_label="View Profile",
            priority="high",
        )

    async def get_user_roles(
        self,
        user_id: UUID,
        tenant_id: UUID,
        current_user_id: Optional[UUID] = None,
    ) -> List[Role]:
        """Get all roles assigned to a user in a tenant"""

        result = await self.session.execute(
            select(Role)
            .join(UserTenantRole)
            .where(UserTenantRole.user_id == user_id, UserTenantRole.tenant_id == tenant_id)
        )

        roles = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="get_roles",
            resource_type="user_role",
            status="success",
            tenant_id=tenant_id,
            user_id=current_user_id,
            resource_id=str(user_id),
            details=f"Retrieved {len(roles)} roles for user {user_id}",
        )

        return roles

    async def add_user_to_tenant(
        self,
        user_id: UUID,
        tenant_id: UUID,
        current_user_id: Optional[UUID] = None,
    ) -> UserTenant:
        """Add a user to a tenant"""

        # Check if user exists
        user = await self.get_user(user_id)

        # Check if tenant exists
        tenant_result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = tenant_result.scalar_one_or_none()

        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")

        # Check if already a member
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.user_id == user_id,
                UserTenant.tenant_id == tenant_id,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            if existing.is_active:
                return existing
            else:
                # Reactivate membership
                existing.is_active = True
                await self.session.commit()
                await self.session.refresh(existing)
                return existing

        # Create new membership
        user_tenant = UserTenant(
            user_id=user_id,
            tenant_id=tenant_id,
            is_active=True,
        )

        self.session.add(user_tenant)
        await self.session.commit()
        await self.session.refresh(user_tenant)

        # Log audit
        await self.log_audit(
            action="add_to_tenant",
            resource_type="user_tenant",
            status="success",
            tenant_id=tenant_id,
            user_id=current_user_id,
            resource_id=str(user_id),
            details=f"Added user '{user.username}' to tenant '{tenant.name}'",
        )

        # Send notification to the user
        await self.send_notification(
            user_id=user_id,
            tenant_id=tenant_id,
            type="added_to_tenant",
            title="Added to Organization",
            message=f"You have been added to {tenant.name}",
            action_url="/dashboard",
            action_label="Go to Dashboard",
            priority="normal",
        )

        # Notify other tenant members
        other_users_result = await self.session.execute(
            select(User)
            .join(UserTenant)
            .where(
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
                User.id != user_id,
            )
        )
        other_users = list(other_users_result.scalars().all())

        for other_user in other_users:
            await self.send_notification(
                user_id=other_user.id,
                tenant_id=tenant_id,
                type="user_joined",
                title="New Team Member",
                message=f"{user.username} joined {tenant.name}",
                action_url="/users",
                action_label="View Users",
                priority="low",
            )

        return user_tenant
