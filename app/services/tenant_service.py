from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from fastapi import HTTPException, status
from typing import List, Optional, TYPE_CHECKING
from uuid import UUID
from app.models import Tenant, UserTenantRole, File, User, UserTenant
from app.schemas import TenantCreate, TenantUpdate, TenantStats
from app.services.base_service import BaseService

if TYPE_CHECKING:
    from app.services.audit_service import AuditService
    from app.services.notification_service import NotificationService


class TenantService(BaseService):
    """Tenant service with dependency injection for audit and notification services"""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: Optional["AuditService"] = None,
        notification_service: Optional["NotificationService"] = None,
    ):
        super().__init__(session, audit_service, notification_service)

    async def create_tenant(
        self,
        tenant_data: TenantCreate,
        owner_id: UUID,
        ip_address: Optional[str] = None,
    ) -> Tenant:
        """Create a new tenant"""

        # Check if slug already exists
        result = await self.session.execute(select(Tenant).where(Tenant.slug == tenant_data.slug))
        existing = result.scalar_one_or_none()

        if existing:
            await self.log_audit(
                action="create",
                resource_type="tenant",
                status="failed",
                user_id=owner_id,
                details=f"Tenant with slug {tenant_data.slug} already exists",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tenant with this slug already exists",
            )

        # Create tenant
        tenant = Tenant(**tenant_data.model_dump())
        self.session.add(tenant)
        await self.session.commit()
        await self.session.refresh(tenant)

        # Add owner as member with admin role
        user_tenant = UserTenant(
            user_id=owner_id,
            tenant_id=tenant.id,
            is_active=True,
        )
        self.session.add(user_tenant)

        # Create UserTenantRole entry
        user_tenant_role = UserTenantRole(
            user_id=owner_id,
            tenant_id=tenant.id,
        )
        self.session.add(user_tenant_role)
        await self.session.commit()

        # Log audit
        await self.log_audit(
            action="create",
            resource_type="tenant",
            status="success",
            tenant_id=tenant.id,
            user_id=owner_id,
            resource_id=str(tenant.id),
            details=f"Created tenant: {tenant.name} (slug: {tenant.slug})",
            ip_address=ip_address,
        )

        # Send notification to owner
        await self.send_notification(
            user_id=owner_id,
            tenant_id=tenant.id,
            type="tenant_created",
            title="Organization Created",
            message=f"Successfully created organization: {tenant.name}",
            action_url="/dashboard",
            action_label="Go to Dashboard",
            priority="normal",
        )

        return tenant

    async def get_tenant(
        self,
        tenant_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> Tenant:
        """Get a tenant by ID"""

        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()

        if not tenant:
            await self.log_audit(
                action="get",
                resource_type="tenant",
                status="failed",
                tenant_id=tenant_id,
                user_id=user_id,
                details=f"Tenant {tenant_id} not found",
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tenant not found",
            )

        return tenant

    async def list_tenants(
        self,
        skip: int = 0,
        limit: int = 100,
        user_id: Optional[UUID] = None,
    ) -> List[Tenant]:
        """List all tenants"""

        result = await self.session.execute(select(Tenant).offset(skip).limit(limit))
        tenants = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="list",
            resource_type="tenant",
            status="success",
            user_id=user_id,
            details=f"Listed {len(tenants)} tenants",
        )

        return tenants

    async def update_tenant(
        self,
        tenant_id: UUID,
        tenant_data: TenantUpdate,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> Tenant:
        """Update a tenant"""

        tenant = await self.get_tenant(tenant_id, user_id)

        # Store old values for audit
        changes = []
        for key, value in tenant_data.model_dump(exclude_unset=True).items():
            old_value = getattr(tenant, key, None)
            if old_value != value:
                changes.append(f"{key}: {old_value} → {value}")
                setattr(tenant, key, value)

        await self.session.commit()
        await self.session.refresh(tenant)

        # Log audit
        await self.log_audit(
            action="update",
            resource_type="tenant",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            resource_id=str(tenant_id),
            details=f"Updated tenant: {', '.join(changes)}" if changes else "Tenant updated",
            ip_address=ip_address,
        )

        # Notify all tenant members about significant changes
        if any(
            key in ["name", "is_active"]
            for key in tenant_data.model_dump(exclude_unset=True).keys()
        ):
            # Get all tenant members
            result = await self.session.execute(
                select(User)
                .join(UserTenant)
                .where(
                    UserTenant.tenant_id == tenant_id,
                    UserTenant.is_active == True,
                )
            )
            members = list(result.scalars().all())

            for member in members:
                if member.id != user_id:  # Don't notify the person who made the change
                    await self.send_notification(
                        user_id=member.id,
                        tenant_id=tenant_id,
                        type="tenant_updated",
                        title="Organization Updated",
                        message=f"{tenant.name} has been updated",
                        action_url="/tenant-settings",
                        action_label="View Settings",
                        priority="low",
                    )

        return tenant

    async def delete_tenant(
        self,
        tenant_id: UUID,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """Delete a tenant"""

        tenant = await self.get_tenant(tenant_id, user_id)

        # Get all members before deletion for notifications
        result = await self.session.execute(
            select(User)
            .join(UserTenant)
            .where(
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
            )
        )
        members = list(result.scalars().all())

        tenant_name = tenant.name

        # Delete tenant
        await self.session.delete(tenant)
        await self.session.commit()

        # Log audit
        await self.log_audit(
            action="delete",
            resource_type="tenant",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            resource_id=str(tenant_id),
            details=f"Deleted tenant: {tenant_name}",
            ip_address=ip_address,
        )

        # Notify all members
        for member in members:
            await self.send_notification(
                user_id=member.id,
                type="tenant_deleted",
                title="Organization Deleted",
                message=f"The organization '{tenant_name}' has been deleted",
                priority="urgent",
            )

    async def get_tenant_stats(
        self,
        tenant_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> TenantStats:
        """Get tenant usage statistics"""

        tenant = await self.get_tenant(tenant_id, user_id)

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

        # Log audit
        await self.log_audit(
            action="get_stats",
            resource_type="tenant",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            details=f"Retrieved stats for tenant: {tenant.name}",
        )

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

    async def add_user_to_tenant(
        self,
        tenant_id: UUID,
        user_id: UUID,
        admin_user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """Add a user to a tenant"""

        # Check if already exists
        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.user_id == user_id,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            await self.log_audit(
                action="add_user",
                resource_type="tenant",
                status="failed",
                tenant_id=tenant_id,
                user_id=admin_user_id,
                details=f"User {user_id} already belongs to tenant",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User already belongs to this tenant",
            )

        # Add UserTenant entry
        user_tenant = UserTenant(
            user_id=user_id,
            tenant_id=tenant_id,
            is_active=True,
        )
        self.session.add(user_tenant)

        # Add UserTenantRole entry
        user_tenant_role = UserTenantRole(
            user_id=user_id,
            tenant_id=tenant_id,
        )
        self.session.add(user_tenant_role)
        await self.session.commit()

        # Get tenant and user info
        tenant = await self.get_tenant(tenant_id)
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one()

        # Log audit
        await self.log_audit(
            action="add_user",
            resource_type="tenant",
            status="success",
            tenant_id=tenant_id,
            user_id=admin_user_id,
            details=f"Added user {user.username} to tenant {tenant.name}",
            ip_address=ip_address,
        )

        # Notify the added user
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
        result = await self.session.execute(
            select(User)
            .join(UserTenant)
            .where(
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
                User.id != user_id,
            )
        )
        members = list(result.scalars().all())

        for member in members:
            if member.id != admin_user_id:  # Don't notify admin who added them
                await self.send_notification(
                    user_id=member.id,
                    tenant_id=tenant_id,
                    type="user_joined",
                    title="New Team Member",
                    message=f"{user.username} joined {tenant.name}",
                    action_url="/users",
                    action_label="View Users",
                    priority="low",
                )

    async def remove_user_from_tenant(
        self,
        tenant_id: UUID,
        user_id: UUID,
        admin_user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """Remove a user from a tenant"""

        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.user_id == user_id,
            )
        )
        user_tenant_role = result.scalar_one_or_none()

        if not user_tenant_role:
            await self.log_audit(
                action="remove_user",
                resource_type="tenant",
                status="failed",
                tenant_id=tenant_id,
                user_id=admin_user_id,
                details=f"User {user_id} not found in tenant",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found in this tenant",
            )

        # Get info before deletion
        tenant = await self.get_tenant(tenant_id)
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one()

        # Deactivate UserTenant
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.tenant_id == tenant_id,
                UserTenant.user_id == user_id,
            )
        )
        user_tenant = result.scalar_one_or_none()
        if user_tenant:
            user_tenant.is_active = False

        # Delete UserTenantRole
        await self.session.delete(user_tenant_role)
        await self.session.commit()

        # Log audit
        await self.log_audit(
            action="remove_user",
            resource_type="tenant",
            status="success",
            tenant_id=tenant_id,
            user_id=admin_user_id,
            details=f"Removed user {user.username} from tenant {tenant.name}",
            ip_address=ip_address,
        )

        # Notify the removed user
        await self.send_notification(
            user_id=user_id,
            type="removed_from_tenant",
            title="Removed from Organization",
            message=f"You have been removed from {tenant.name}",
            priority="high",
        )

    async def get_tenant_users(
        self,
        tenant_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> List[User]:
        """Get all users in a tenant"""

        result = await self.session.execute(
            select(User)
            .join(UserTenant)
            .where(
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
            )
        )
        users = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="list_users",
            resource_type="tenant",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            details=f"Listed {len(users)} users in tenant",
        )

        return users
