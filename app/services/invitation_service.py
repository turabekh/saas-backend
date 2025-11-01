from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import List
from uuid import UUID
from datetime import datetime, timedelta
import secrets
from app.models import Invitation, User, UserTenant, UserTenantRole, Tenant, Role
from app.schemas import InvitationCreate, InvitationAccept
from app.core.security import get_password_hash


class InvitationService:
    def __init__(self, session: AsyncSession):
        self.session = session

    def generate_token(self) -> str:
        return secrets.token_urlsafe(32)

    async def create_invitation(
        self,
        tenant_id: UUID,
        invitation_data: InvitationCreate,
        invited_by: UUID,
    ) -> Invitation:
        result = await self.session.execute(select(User).where(User.email == invitation_data.email))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            result = await self.session.execute(
                select(UserTenant).where(
                    UserTenant.user_id == existing_user.id,
                    UserTenant.tenant_id == tenant_id,
                )
            )
            user_tenant = result.scalar_one_or_none()

            if user_tenant and user_tenant.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="User is already a member of this tenant",
                )

        result = await self.session.execute(
            select(Invitation).where(
                Invitation.email == invitation_data.email,
                Invitation.tenant_id == tenant_id,
                Invitation.status == "pending",
            )
        )
        existing_invitation = result.scalar_one_or_none()

        if existing_invitation and existing_invitation.is_valid():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An active invitation already exists for this email",
            )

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

        # Lazy import to avoid circular dependency
        from app.celery.tasks import send_invitation_email_task

        send_invitation_email_task.delay(
            to_email=invitation.email,
            tenant_name=tenant.name,
            invited_by=inviter.username,
            invitation_token=invitation.token,
            role_name=role_name,
        )

        return invitation

    async def get_invitation_by_token(self, token: str) -> Invitation:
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

    async def accept_invitation(self, accept_data: InvitationAccept) -> User:
        invitation = await self.get_invitation_by_token(accept_data.token)

        result = await self.session.execute(select(User).where(User.email == invitation.email))
        user = result.scalar_one_or_none()

        is_new_user = False
        if not user:
            is_new_user = True
            user = User(
                email=invitation.email,
                username=accept_data.username,
                hashed_password=get_password_hash(accept_data.password),
                is_active=True,
            )
            self.session.add(user)
            await self.session.flush()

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

        invitation.status = "accepted"
        invitation.accepted_at = datetime.utcnow()

        await self.session.commit()
        await self.session.refresh(user)

        if is_new_user:
            result = await self.session.execute(
                select(Tenant).where(Tenant.id == invitation.tenant_id)
            )
            tenant = result.scalar_one()

            # Lazy import to avoid circular dependency
            from app.celery.tasks import send_welcome_email_task

            send_welcome_email_task.delay(
                to_email=user.email,
                username=user.username,
                tenant_name=tenant.name,
            )

        return user

    async def list_invitations(self, tenant_id: UUID) -> List[Invitation]:
        result = await self.session.execute(
            select(Invitation)
            .where(Invitation.tenant_id == tenant_id)
            .order_by(Invitation.created_at.desc())
        )
        return list(result.scalars().all())

    async def cancel_invitation(self, invitation_id: UUID):
        result = await self.session.execute(
            select(Invitation).where(Invitation.id == invitation_id)
        )
        invitation = result.scalar_one_or_none()

        if not invitation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invitation not found",
            )

        invitation.status = "cancelled"
        await self.session.commit()
