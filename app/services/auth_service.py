from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status
from typing import Optional, List
from uuid import UUID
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

    async def switch_tenant(self, user_id: UUID, tenant_id: UUID) -> Token:
        result = await self.session.execute(
            select(UserTenant).where(
                UserTenant.user_id == user_id,
                UserTenant.tenant_id == tenant_id,
                UserTenant.is_active == True,
            )
        )
        user_tenant = result.scalar_one_or_none()

        if not user_tenant:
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

        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        return await self.create_tokens(user, tenant_id)
