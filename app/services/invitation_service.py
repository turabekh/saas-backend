from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List, Optional, TYPE_CHECKING
from uuid import UUID
from datetime import datetime, timedelta
import secrets
from app.models import Invitation, User, UserTenant, UserTenantRole, Tenant, Role
from app.schemas import InvitationCreate, InvitationAccept
from app.core.security import get_password_hash
from app.services.base_service import BaseService

if TYPE_CHECKING:
    from app.services.audit_service import AuditService
    from app.services.notification_service import NotificationService


class InvitationService(BaseService):
    """Invitation service with dependency injection for audit and notification services"""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: Optional["AuditService"] = None,
        notification_service: Optional["NotificationService"] = None,
    ):
        super().__init__(session, audit_service, notification_service)

    def generate_token(self) -> str:
        """Generate a secure random token for invitations"""
        return secrets.token_urlsafe(32)

    async def create_invitation(
        self,
        tenant_id: UUID,
        invitation_data: InvitationCreate,
        invited_by: UUID,
    ) -> Invitation:
        """Create a new invitation"""

        # Check if user already exists
        result = await self.session.execute(select(User).where(User.email == invitation_data.email))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            # Check if already a member
            result = await self.session.execute(
                select(UserTenant).where(
                    UserTenant.user_id == existing_user.id,
                    UserTenant.tenant_id == tenant_id,
                )
            )
            user_tenant = result.scalar_one_or_none()

            if user_tenant and user_tenant.is_active:
                await self.log_audit(
                    action="create_invitation",
                    resource_type="invitation",
                    status="failed",
                    tenant_id=tenant_id,
                    user_id=invited_by,
                    details=f"User {invitation_data.email} is already a member",
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="User is already a member of this tenant",
                )

        # Check for existing pending invitation
        result = await self.session.execute(
            select(Invitation).where(
                Invitation.email == invitation_data.email,
                Invitation.tenant_id == tenant_id,
                Invitation.status == "pending",
            )
        )
        existing_invitation = result.scalar_one_or_none()

        if existing_invitation and existing_invitation.is_valid():
            await self.log_audit(
                action="create_invitation",
                resource_type="invitation",
                status="failed",
                tenant_id=tenant_id,
                user_id=invited_by,
                details=f"Active invitation already exists for {invitation_data.email}",
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An active invitation already exists for this email",
            )

        # Generate token and create invitation
        token = self.generate_token()
        expires_at = datetime.utcnow() + timedelta(days=7)

        invitation = Invitation(
            tenant_id=tenant_id,
            email=invitation_data.email,
            role_id=invitation_data.role_id,
            invited_by=invited_by,
            token=token,
            expires_at=expires_at,
        )

        self.session.add(invitation)
        await self.session.commit()
        await self.session.refresh(invitation)

        # Get tenant, inviter, and role info
        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one()

        result = await self.session.execute(select(User).where(User.id == invited_by))
        inviter = result.scalar_one()

        role_name = None
        if invitation_data.role_id:
            result = await self.session.execute(
                select(Role).where(Role.id == invitation_data.role_id)
            )
            role = result.scalar_one_or_none()
            if role:
                role_name = role.name

        # Log audit
        await self.log_audit(
            action="create",
            resource_type="invitation",
            status="success",
            tenant_id=tenant_id,
            user_id=invited_by,
            resource_id=str(invitation.id),
            details=f"Invited {invitation_data.email} to {tenant.name}"
            + (f" with role {role_name}" if role_name else ""),
        )

        # Send notification to invited user if they exist
        if existing_user:
            await self.send_notification(
                user_id=existing_user.id,
                tenant_id=tenant_id,
                type="invitation",
                title="New Invitation",
                message=f"{inviter.username} invited you to join {tenant.name}",
                action_url="/invitations",
                action_label="View Invitation",
                priority="normal",
            )

        # Send email invitation
        try:
            from app.celery.tasks import send_invitation_email_task

            send_invitation_email_task.delay(
                to_email=invitation.email,
                tenant_name=tenant.name,
                invited_by=inviter.username,
                invitation_token=invitation.token,
                role_name=role_name,
            )
        except Exception as e:
            print(f"Failed to send invitation email: {e}")

        return invitation

    async def get_invitation_by_token(self, token: str) -> Invitation:
        """Get invitation by token"""
        result = await self.session.execute(select(Invitation).where(Invitation.token == token))
        invitation = result.scalar_one_or_none()

        if not invitation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invitation not found",
            )

        if not invitation.is_valid():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitation has expired or is no longer valid",
            )

        return invitation

    async def accept_invitation(
        self,
        accept_data: InvitationAccept,
    ) -> User:
        """Accept an invitation"""
        invitation = await self.get_invitation_by_token(accept_data.token)

        # Check if user exists
        result = await self.session.execute(select(User).where(User.email == invitation.email))
        user = result.scalar_one_or_none()

        is_new_user = False
        if not user:
            # Create new user
            is_new_user = True
            user = User(
                email=invitation.email,
                username=accept_data.username,
                hashed_password=get_password_hash(accept_data.password),
                is_active=True,
            )
            self.session.add(user)
            await self.session.flush()

        # Add user to tenant
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.user_id == user.id,
                UserTenant.tenant_id == invitation.tenant_id,
            )
        )
        user_tenant = result.scalar_one_or_none()

        if not user_tenant:
            user_tenant = UserTenant(
                user_id=user.id,
                tenant_id=invitation.tenant_id,
                is_active=True,
            )
            self.session.add(user_tenant)
        else:
            user_tenant.is_active = True

        # Assign role if specified
        if invitation.role_id:
            result = await self.session.execute(
                select(UserTenantRole).where(
                    UserTenantRole.user_id == user.id,
                    UserTenantRole.tenant_id == invitation.tenant_id,
                    UserTenantRole.role_id == invitation.role_id,
                )
            )
            user_role = result.scalar_one_or_none()

            if not user_role:
                user_role = UserTenantRole(
                    user_id=user.id,
                    tenant_id=invitation.tenant_id,
                    role_id=invitation.role_id,
                )
                self.session.add(user_role)

        # Mark invitation as accepted
        invitation.status = "accepted"
        invitation.accepted_at = datetime.utcnow()

        await self.session.commit()
        await self.session.refresh(user)

        # Get tenant info
        result = await self.session.execute(select(Tenant).where(Tenant.id == invitation.tenant_id))
        tenant = result.scalar_one()

        # Log audit
        await self.log_audit(
            action="accept",
            resource_type="invitation",
            status="success",
            tenant_id=invitation.tenant_id,
            user_id=user.id,
            resource_id=str(invitation.id),
            details=f"User {user.username} accepted invitation to {tenant.name}",
        )

        # Send notification to inviter
        await self.send_notification(
            user_id=invitation.invited_by,
            tenant_id=invitation.tenant_id,
            type="invitation_accepted",
            title="Invitation Accepted",
            message=f"{user.username} accepted your invitation to join {tenant.name}",
            action_url="/users",
            action_label="View Users",
            priority="normal",
        )

        # Notify other tenant members about new member
        result = await self.session.execute(
            select(User)
            .join(UserTenant)
            .where(
                UserTenant.tenant_id == invitation.tenant_id,
                UserTenant.is_active == True,
                User.id != user.id,
            )
        )
        tenant_members = list(result.scalars().all())

        for member in tenant_members:
            if member.id != invitation.invited_by:  # Don't notify inviter twice
                await self.send_notification(
                    user_id=member.id,
                    tenant_id=invitation.tenant_id,
                    type="user_joined",
                    title="New Team Member",
                    message=f"{user.username} joined {tenant.name}",
                    action_url="/users",
                    action_label="View Users",
                    priority="low",
                )

        # Send welcome email for new users
        if is_new_user:
            try:
                from app.celery.tasks import send_welcome_email_task

                send_welcome_email_task.delay(
                    to_email=user.email,
                    username=user.username,
                    tenant_name=tenant.name,
                )
            except Exception as e:
                print(f"Failed to send welcome email: {e}")

        return user

    async def list_invitations(
        self,
        tenant_id: UUID,
        current_user_id: Optional[UUID] = None,
    ) -> List[Invitation]:
        """List all invitations for a tenant"""
        result = await self.session.execute(
            select(Invitation)
            .where(Invitation.tenant_id == tenant_id)
            .order_by(Invitation.created_at.desc())
        )
        invitations = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="list",
            resource_type="invitation",
            status="success",
            tenant_id=tenant_id,
            user_id=current_user_id,
            details=f"Listed {len(invitations)} invitations",
        )

        return invitations

    async def cancel_invitation(
        self,
        invitation_id: UUID,
        current_user_id: Optional[UUID] = None,
    ):
        """Cancel an invitation"""
        result = await self.session.execute(
            select(Invitation).where(Invitation.id == invitation_id)
        )
        invitation = result.scalar_one_or_none()

        if not invitation:
            await self.log_audit(
                action="cancel",
                resource_type="invitation",
                status="failed",
                user_id=current_user_id,
                details=f"Invitation {invitation_id} not found",
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invitation not found",
            )

        invitation.status = "cancelled"
        await self.session.commit()

        # Log audit
        await self.log_audit(
            action="cancel",
            resource_type="invitation",
            status="success",
            tenant_id=invitation.tenant_id,
            user_id=current_user_id,
            resource_id=str(invitation_id),
            details=f"Cancelled invitation for {invitation.email}",
        )

        # Notify invited user if they exist
        result = await self.session.execute(select(User).where(User.email == invitation.email))
        invited_user = result.scalar_one_or_none()

        if invited_user:
            result = await self.session.execute(
                select(Tenant).where(Tenant.id == invitation.tenant_id)
            )
            tenant = result.scalar_one_or_none()

            await self.send_notification(
                user_id=invited_user.id,
                tenant_id=invitation.tenant_id,
                type="invitation_cancelled",
                title="Invitation Cancelled",
                message=f"The invitation to join {tenant.name if tenant else 'the organization'} has been cancelled",
                priority="low",
            )
