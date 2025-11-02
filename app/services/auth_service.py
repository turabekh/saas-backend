from app.models.password_reset import PasswordReset
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import Optional, List
from uuid import UUID
from datetime import datetime, timedelta
import secrets
from app.models import User, UserTenant, Tenant
from app.schemas import UserRegister, UserLogin, Token
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
)


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def register_user(self, user_data: UserRegister) -> User:
        result = await self.session.execute(
            select(User).where(
                (User.email == user_data.email) | (User.username == user_data.username)
            )
        )
        existing_user = result.scalar_one_or_none()

        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email or username already exists",
            )

        hashed_password = get_password_hash(user_data.password)

        user = User(
            email=user_data.email,
            username=user_data.username,
            hashed_password=hashed_password,
        )

        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def authenticate_user(self, login_data: UserLogin) -> User:
        result = await self.session.execute(
            select(User).where(User.username == login_data.username)
        )
        user = result.scalar_one_or_none()

        if not user or not verify_password(login_data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive",
            )

        return user

    async def get_user_tenants(self, user_id: UUID) -> List[UUID]:
        result = await self.session.execute(
            select(UserTenant.tenant_id).where(
                UserTenant.user_id == user_id, UserTenant.is_active == True
            )
        )
        tenant_ids = result.scalars().all()
        return list(tenant_ids)

    async def create_tokens(self, user: User, tenant_id: Optional[UUID] = None) -> Token:
        token_data = {
            "user_id": str(user.id),
            "is_superadmin": user.is_superadmin,
        }

        if tenant_id:
            token_data["tenant_id"] = str(tenant_id)

        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)

        return Token(
            access_token=access_token,
            refresh_token=refresh_token,
        )

    async def switch_tenant(self, user: User, tenant_id: UUID) -> Token:
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.user_id == user.id,
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
            )
        )
        user_tenant = result.scalar_one_or_none()

        if not user_tenant and not user.is_superadmin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User does not have access to this tenant",
            )

        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()

        if not tenant or not tenant.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant is not available",
            )

        result = await self.session.execute(select(User).where(User.id == user.id))
        user = result.scalar_one_or_none()

        return await self.create_tokens(user, tenant_id)

    async def request_password_reset(self, email: str) -> PasswordReset:
        """Request password reset - send email with token"""
        result = await self.session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user:
            # Don't reveal if email exists
            raise HTTPException(
                status_code=status.HTTP_200_OK,
                detail="If the email exists, a reset link has been sent",
            )

        # Generate secure token
        token = secrets.token_urlsafe(32)
        expires_at = datetime.utcnow() + timedelta(hours=1)

        # Invalidate old tokens
        result = await self.session.execute(
            select(PasswordReset).where(
                PasswordReset.user_id == user.id, PasswordReset.used == False
            )
        )
        old_tokens = result.scalars().all()
        for old_token in old_tokens:
            old_token.used = True

        # Create new reset token
        reset = PasswordReset(
            user_id=user.id,
            token=token,
            expires_at=expires_at,
        )

        self.session.add(reset)
        await self.session.commit()
        await self.session.refresh(reset)

        # Send email (lazy import to avoid circular dependency)
        from app.celery.tasks import send_password_reset_email_task

        send_password_reset_email_task.delay(
            to_email=user.email,
            username=user.username,
            reset_token=token,
        )

        return reset

    async def reset_password(self, token: str, new_password: str) -> User:
        """Reset password using token"""
        result = await self.session.execute(
            select(PasswordReset).where(PasswordReset.token == token)
        )
        reset = result.scalar_one_or_none()

        if not reset or not reset.is_valid():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token"
            )

        # Get user
        result = await self.session.execute(select(User).where(User.id == reset.user_id))
        user = result.scalar_one()

        # Update password
        user.hashed_password = get_password_hash(new_password)

        # Mark token as used
        reset.used = True
        reset.used_at = datetime.utcnow()

        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def change_password(self, user: User, current_password: str, new_password: str) -> User:
        """Change password (requires current password)"""
        if not verify_password(current_password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect"
            )

        user.hashed_password = get_password_hash(new_password)
        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def update_email(self, user: User, new_email: str, password: str) -> User:
        """Update email (requires password confirmation)"""
        if not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Password is incorrect"
            )

        # Check if email already exists
        result = await self.session.execute(select(User).where(User.email == new_email))
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Email already in use"
            )

        user.email = new_email
        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def update_username(self, user: User, new_username: str) -> User:
        """Update username"""
        # Check if username already exists
        result = await self.session.execute(select(User).where(User.username == new_username))
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken"
            )

        user.username = new_username
        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def deactivate_user(self, user_id: UUID) -> User:
        """Deactivate user account"""
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        user.is_active = False
        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def activate_user(self, user_id: UUID) -> User:
        """Activate user account"""
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        user.is_active = True
        await self.session.commit()
        await self.session.refresh(user)

        return user
