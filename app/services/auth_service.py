from app.models.password_reset import PasswordReset
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import Optional, List, TYPE_CHECKING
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
from app.services.base_service import BaseService

if TYPE_CHECKING:
    from app.services.audit_service import AuditService
    from app.services.notification_service import NotificationService


class AuthService(BaseService):
    """Authentication service with dependency injection for audit and notification services"""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: Optional["AuditService"] = None,
        notification_service: Optional["NotificationService"] = None,
    ):
        super().__init__(session, audit_service, notification_service)

    async def register_user(
        self,
        user_data: UserRegister,
        ip_address: Optional[str] = None,
    ) -> User:
        """Register a new user"""

        # Check if user already exists
        result = await self.session.execute(
            select(User).where(
                (User.email == user_data.email) | (User.username == user_data.username)
            )
        )
        existing_user = result.scalar_one_or_none()

        if existing_user:
            await self.log_audit(
                action="register",
                resource_type="user",
                status="failed",
                details=f"User with email {user_data.email} or username {user_data.username} already exists",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email or username already exists",
            )

        # Create user
        hashed_password = get_password_hash(user_data.password)

        user = User(
            email=user_data.email,
            username=user_data.username,
            hashed_password=hashed_password,
        )

        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)

        # Log audit
        await self.log_audit(
            action="register",
            resource_type="user",
            status="success",
            user_id=user.id,
            resource_id=str(user.id),
            details=f"User {user.username} registered successfully",
            ip_address=ip_address,
        )

        # Send welcome notification
        await self.send_notification(
            user_id=user.id,
            type="welcome",
            title="Welcome!",
            message=f"Welcome to our platform, {user.username}! Your account has been created successfully.",
            action_url="/dashboard",
            action_label="Get Started",
            priority="normal",
        )

        return user

    async def authenticate_user(
        self,
        login_data: UserLogin,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        """Authenticate a user"""

        result = await self.session.execute(
            select(User).where(User.username == login_data.username)
        )
        user = result.scalar_one_or_none()

        if not user or not verify_password(login_data.password, user.hashed_password):
            await self.log_audit(
                action="login",
                resource_type="user",
                status="failed",
                details=f"Failed login attempt for username: {login_data.username}",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
            )

        if not user.is_active:
            await self.log_audit(
                action="login",
                resource_type="user",
                status="failed",
                user_id=user.id,
                details=f"Login attempt for inactive user: {user.username}",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive",
            )

        # Log successful login
        await self.log_audit(
            action="login",
            resource_type="user",
            status="success",
            user_id=user.id,
            details=f"User {user.username} logged in successfully",
            ip_address=ip_address,
            user_agent=user_agent,
        )

        # Send login notification
        await self.send_notification(
            user_id=user.id,
            type="security",
            title="New Login",
            message=f"New login to your account from {ip_address or 'unknown location'}",
            priority="low",
        )

        return user

    async def get_user_tenants(self, user_id: UUID) -> List[UUID]:
        """Get all tenant IDs for a user"""
        result = await self.session.execute(
            select(UserTenant.tenant_id).where(
                UserTenant.user_id == user_id, UserTenant.is_active == True
            )
        )
        tenant_ids = result.scalars().all()
        return list(tenant_ids)

    async def create_tokens(self, user: User, tenant_id: Optional[UUID] = None) -> Token:
        """Create access and refresh tokens"""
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

    async def switch_tenant(
        self,
        user: User,
        tenant_id: UUID,
        ip_address: Optional[str] = None,
    ) -> Token:
        """Switch user's active tenant"""

        # Check if user has access to tenant
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.user_id == user.id,
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
            )
        )
        user_tenant = result.scalar_one_or_none()

        if not user_tenant and not user.is_superadmin:
            await self.log_audit(
                action="switch_tenant",
                resource_type="user",
                status="failed",
                tenant_id=tenant_id,
                user_id=user.id,
                details=f"User does not have access to tenant {tenant_id}",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User does not have access to this tenant",
            )

        # Check if tenant is active
        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()

        if not tenant or not tenant.is_active:
            await self.log_audit(
                action="switch_tenant",
                resource_type="user",
                status="failed",
                tenant_id=tenant_id,
                user_id=user.id,
                details="Tenant is not available",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant is not available",
            )

        # Log tenant switch
        await self.log_audit(
            action="switch_tenant",
            resource_type="user",
            status="success",
            tenant_id=tenant_id,
            user_id=user.id,
            details=f"User switched to tenant {tenant.name}",
            ip_address=ip_address,
        )

        return await self.create_tokens(user, tenant_id)

    async def request_password_reset(
        self,
        email: str,
        ip_address: Optional[str] = None,
    ) -> PasswordReset:
        """Request password reset - send email with token"""

        result = await self.session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user:
            # Log attempt but don't reveal if email exists
            await self.log_audit(
                action="password_reset_request",
                resource_type="user",
                status="failed",
                details=f"Password reset requested for non-existent email: {email}",
                ip_address=ip_address,
            )
            # Return success to not reveal if email exists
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

        # Log audit
        await self.log_audit(
            action="password_reset_request",
            resource_type="user",
            status="success",
            user_id=user.id,
            details=f"Password reset requested for {user.email}",
            ip_address=ip_address,
        )

        # Send notification
        await self.send_notification(
            user_id=user.id,
            type="security",
            title="Password Reset Requested",
            message="A password reset was requested for your account. If this wasn't you, please secure your account immediately.",
            priority="high",
        )

        # Send email
        try:
            from app.celery.tasks import send_password_reset_email_task

            send_password_reset_email_task.delay(
                to_email=user.email,
                username=user.username,
                reset_token=token,
            )
        except Exception as e:
            print(f"Failed to send password reset email: {e}")

        return reset

    async def reset_password(
        self,
        token: str,
        new_password: str,
        ip_address: Optional[str] = None,
    ) -> User:
        """Reset password using token"""

        result = await self.session.execute(
            select(PasswordReset).where(PasswordReset.token == token)
        )
        reset = result.scalar_one_or_none()

        if not reset or not reset.is_valid():
            await self.log_audit(
                action="password_reset",
                resource_type="user",
                status="failed",
                details="Invalid or expired reset token used",
                ip_address=ip_address,
            )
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

        # Log audit
        await self.log_audit(
            action="password_reset",
            resource_type="user",
            status="success",
            user_id=user.id,
            details=f"Password reset successfully for {user.username}",
            ip_address=ip_address,
        )

        # Send notification
        await self.send_notification(
            user_id=user.id,
            type="security",
            title="Password Changed",
            message="Your password has been successfully reset. If this wasn't you, please contact support immediately.",
            priority="high",
        )

        return user

    async def change_password(
        self,
        user: User,
        current_password: str,
        new_password: str,
        ip_address: Optional[str] = None,
    ) -> User:
        """Change password (requires current password)"""

        if not verify_password(current_password, user.hashed_password):
            await self.log_audit(
                action="password_change",
                resource_type="user",
                status="failed",
                user_id=user.id,
                details="Incorrect current password provided",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect"
            )

        user.hashed_password = get_password_hash(new_password)
        await self.session.commit()
        await self.session.refresh(user)

        # Log audit
        await self.log_audit(
            action="password_change",
            resource_type="user",
            status="success",
            user_id=user.id,
            details="Password changed successfully",
            ip_address=ip_address,
        )

        # Send notification
        await self.send_notification(
            user_id=user.id,
            type="security",
            title="Password Changed",
            message="Your password has been changed successfully.",
            priority="normal",
        )

        return user

    async def update_email(
        self,
        user: User,
        new_email: str,
        password: str,
        ip_address: Optional[str] = None,
    ) -> User:
        """Update email (requires password confirmation)"""

        if not verify_password(password, user.hashed_password):
            await self.log_audit(
                action="email_update",
                resource_type="user",
                status="failed",
                user_id=user.id,
                details="Incorrect password provided for email update",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Password is incorrect"
            )

        # Check if email already exists
        result = await self.session.execute(select(User).where(User.email == new_email))
        if result.scalar_one_or_none():
            await self.log_audit(
                action="email_update",
                resource_type="user",
                status="failed",
                user_id=user.id,
                details=f"Email {new_email} already in use",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Email already in use"
            )

        old_email = user.email
        user.email = new_email
        await self.session.commit()
        await self.session.refresh(user)

        # Log audit
        await self.log_audit(
            action="email_update",
            resource_type="user",
            status="success",
            user_id=user.id,
            details=f"Email changed from {old_email} to {new_email}",
            ip_address=ip_address,
        )

        # Send notification
        await self.send_notification(
            user_id=user.id,
            type="security",
            title="Email Updated",
            message=f"Your email has been changed to {new_email}",
            priority="normal",
        )

        return user

    async def update_username(
        self,
        user: User,
        new_username: str,
        ip_address: Optional[str] = None,
    ) -> User:
        """Update username"""

        # Check if username already exists
        result = await self.session.execute(select(User).where(User.username == new_username))
        if result.scalar_one_or_none():
            await self.log_audit(
                action="username_update",
                resource_type="user",
                status="failed",
                user_id=user.id,
                details=f"Username {new_username} already taken",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken"
            )

        old_username = user.username
        user.username = new_username
        await self.session.commit()
        await self.session.refresh(user)

        # Log audit
        await self.log_audit(
            action="username_update",
            resource_type="user",
            status="success",
            user_id=user.id,
            details=f"Username changed from {old_username} to {new_username}",
            ip_address=ip_address,
        )

        # Send notification
        await self.send_notification(
            user_id=user.id,
            type="profile_updated",
            title="Username Updated",
            message=f"Your username has been changed to {new_username}",
            priority="low",
        )

        return user

    async def deactivate_user(
        self,
        user_id: UUID,
        admin_user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> User:
        """Deactivate user account"""

        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        user.is_active = False
        await self.session.commit()
        await self.session.refresh(user)

        # Log audit
        await self.log_audit(
            action="deactivate",
            resource_type="user",
            status="success",
            user_id=admin_user_id,
            resource_id=str(user_id),
            details=f"User {user.username} deactivated",
            ip_address=ip_address,
        )

        # Send notification
        await self.send_notification(
            user_id=user_id,
            type="security",
            title="Account Deactivated",
            message="Your account has been deactivated. Contact support if you believe this is an error.",
            priority="urgent",
        )

        return user

    async def activate_user(
        self,
        user_id: UUID,
        admin_user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> User:
        """Activate user account"""

        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        user.is_active = True
        await self.session.commit()
        await self.session.refresh(user)

        # Log audit
        await self.log_audit(
            action="activate",
            resource_type="user",
            status="success",
            user_id=admin_user_id,
            resource_id=str(user_id),
            details=f"User {user.username} activated",
            ip_address=ip_address,
        )

        # Send notification
        await self.send_notification(
            user_id=user_id,
            type="security",
            title="Account Activated",
            message="Your account has been activated. Welcome back!",
            priority="normal",
        )

        return user
