from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List, Optional, TYPE_CHECKING
from uuid import UUID
from app.models import Permission
from app.schemas import PermissionCreate
from app.services.base_service import BaseService

if TYPE_CHECKING:
    from app.services.audit_service import AuditService


class PermissionService(BaseService):
    """Permission service with dependency injection for audit service"""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: Optional["AuditService"] = None,
        notification_service: Optional["NotificationService"] = None,
    ):
        super().__init__(session, audit_service, notification_service)

    async def create_permission(
        self,
        permission_data: PermissionCreate,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> Permission:
        """Create a new permission"""

        # Check if permission already exists
        result = await self.session.execute(
            select(Permission).where(Permission.name == permission_data.name)
        )
        existing = result.scalar_one_or_none()

        if existing:
            await self.log_audit(
                action="create",
                resource_type="permission",
                status="failed",
                user_id=user_id,
                details=f"Permission '{permission_data.name}' already exists",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Permission already exists",
            )

        # Create permission
        permission = Permission(**permission_data.model_dump())

        self.session.add(permission)
        await self.session.commit()
        await self.session.refresh(permission)

        # Log audit
        await self.log_audit(
            action="create",
            resource_type="permission",
            status="success",
            user_id=user_id,
            resource_id=str(permission.id),
            details=f"Created permission: {permission.name}"
            + (f" - {permission.description}" if permission.description else ""),
            ip_address=ip_address,
        )

        return permission

    async def get_permission(
        self,
        permission_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> Permission:
        """Get a permission by ID"""

        result = await self.session.execute(
            select(Permission).where(Permission.id == permission_id)
        )
        permission = result.scalar_one_or_none()

        if not permission:
            await self.log_audit(
                action="get",
                resource_type="permission",
                status="failed",
                user_id=user_id,
                details=f"Permission {permission_id} not found",
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Permission not found",
            )

        return permission

    async def list_permissions(
        self,
        user_id: Optional[UUID] = None,
    ) -> List[Permission]:
        """List all permissions"""

        result = await self.session.execute(select(Permission))
        permissions = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="list",
            resource_type="permission",
            status="success",
            user_id=user_id,
            details=f"Listed {len(permissions)} permissions",
        )

        return permissions

    async def delete_permission(
        self,
        permission_id: UUID,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """Delete a permission"""

        permission = await self.get_permission(permission_id, user_id)
        permission_name = permission.name

        await self.session.delete(permission)
        await self.session.commit()

        # Log audit
        await self.log_audit(
            action="delete",
            resource_type="permission",
            status="success",
            user_id=user_id,
            resource_id=str(permission_id),
            details=f"Deleted permission: {permission_name}",
            ip_address=ip_address,
        )
