from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime
import json
from app.models import PermissionContext, User, Role, Permission, UserTenantRole, RolePermission


class AdvancedPermissionService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def grant_resource_permission(
        self,
        tenant_id: UUID,
        user_id: UUID,
        resource_type: str,
        permission: str,
        resource_id: Optional[str] = None,
        conditions: Optional[Dict[str, Any]] = None,
        expires_at: Optional[datetime] = None,
    ) -> PermissionContext:
        """Grant a specific permission to a user for a resource"""
        perm_context = PermissionContext(
            tenant_id=tenant_id,
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            permission=permission,
            granted=True,
            conditions=json.dumps(conditions) if conditions else None,
            expires_at=expires_at.isoformat() if expires_at else None,
        )

        self.session.add(perm_context)
        await self.session.commit()
        await self.session.refresh(perm_context)

        return perm_context

    async def revoke_resource_permission(
        self,
        tenant_id: UUID,
        user_id: UUID,
        resource_type: str,
        permission: str,
        resource_id: Optional[str] = None,
    ) -> PermissionContext:
        """Revoke a specific permission from a user for a resource"""
        perm_context = PermissionContext(
            tenant_id=tenant_id,
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            permission=permission,
            granted=False,
        )

        self.session.add(perm_context)
        await self.session.commit()
        await self.session.refresh(perm_context)

        return perm_context

    async def check_resource_permission(
        self,
        tenant_id: UUID,
        user_id: UUID,
        resource_type: str,
        permission: str,
        resource_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Check if user has permission for a specific resource.
        Priority: Explicit deny > Explicit grant > Role-based > Default deny
        """
        # Check explicit permissions (grants and denies)
        result = await self.session.execute(
            select(PermissionContext)
            .where(
                PermissionContext.tenant_id == tenant_id,
                PermissionContext.user_id == user_id,
                PermissionContext.resource_type == resource_type,
                PermissionContext.permission == permission,
                or_(
                    PermissionContext.resource_id == resource_id,
                    PermissionContext.resource_id.is_(None),
                ),
            )
            .order_by(
                PermissionContext.resource_id.desc().nulls_last(),
                PermissionContext.created_at.desc(),
            )
        )
        perm_contexts = list(result.scalars().all())

        # Check for explicit deny first
        for perm_context in perm_contexts:
            if not perm_context.granted:
                return False

            # Check if permission has expired
            if perm_context.expires_at:
                expires = datetime.fromisoformat(perm_context.expires_at)
                if datetime.utcnow() > expires:
                    continue

            # Check conditions if present
            if perm_context.conditions:
                conditions = json.loads(perm_context.conditions)
                if not self._evaluate_conditions(conditions, context or {}):
                    continue

            # Explicit grant found
            return True

        # Check role-based permissions
        result = await self.session.execute(
            select(UserTenantRole).where(
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.user_id == user_id,
            )
        )
        user_roles = list(result.scalars().all())

        for user_role in user_roles:
            result = await self.session.execute(
                select(RolePermission)
                .join(Permission)
                .where(
                    RolePermission.role_id == user_role.role_id,
                    Permission.name == permission,
                )
            )
            role_permission = result.scalar_one_or_none()

            if role_permission:
                return True

        # Default deny
        return False

    def _evaluate_conditions(self, conditions: Dict[str, Any], context: Dict[str, Any]) -> bool:
        """
        Evaluate ABAC conditions.
        Conditions format: {"field": "value", "operator": "eq/ne/gt/lt/in"}
        """
        for key, condition in conditions.items():
            if isinstance(condition, dict):
                operator = condition.get("operator", "eq")
                value = condition.get("value")
                context_value = context.get(key)

                if operator == "eq" and context_value != value:
                    return False
                elif operator == "ne" and context_value == value:
                    return False
                elif operator == "gt" and not (context_value and context_value > value):
                    return False
                elif operator == "lt" and not (context_value and context_value < value):
                    return False
                elif operator == "in" and context_value not in value:
                    return False
            else:
                # Simple equality check
                if context.get(key) != condition:
                    return False

        return True

    async def get_user_permissions_for_resource(
        self,
        tenant_id: UUID,
        user_id: UUID,
        resource_type: str,
        resource_id: Optional[str] = None,
    ) -> List[str]:
        """Get all permissions a user has for a specific resource"""
        permissions = set()

        # Get explicit permissions
        result = await self.session.execute(
            select(PermissionContext).where(
                PermissionContext.tenant_id == tenant_id,
                PermissionContext.user_id == user_id,
                PermissionContext.resource_type == resource_type,
                PermissionContext.granted == True,
                or_(
                    PermissionContext.resource_id == resource_id,
                    PermissionContext.resource_id.is_(None),
                ),
            )
        )

        for perm_context in result.scalars().all():
            # Check if not expired
            if perm_context.expires_at:
                expires = datetime.fromisoformat(perm_context.expires_at)
                if datetime.utcnow() > expires:
                    continue

            permissions.add(perm_context.permission)

        # Get role-based permissions
        result = await self.session.execute(
            select(Permission)
            .join(RolePermission)
            .join(UserTenantRole)
            .where(
                UserTenantRole.tenant_id == tenant_id,
                UserTenantRole.user_id == user_id,
            )
        )

        for permission in result.scalars().all():
            permissions.add(permission.name)

        return list(permissions)

    async def list_user_resource_permissions(
        self,
        tenant_id: UUID,
        user_id: UUID,
    ) -> List[PermissionContext]:
        """List all explicit resource permissions for a user"""
        result = await self.session.execute(
            select(PermissionContext)
            .where(
                PermissionContext.tenant_id == tenant_id,
                PermissionContext.user_id == user_id,
            )
            .order_by(PermissionContext.created_at.desc())
        )

        return list(result.scalars().all())
