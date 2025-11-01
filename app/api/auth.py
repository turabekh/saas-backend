from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import get_current_user
from app.schemas import UserRegister, UserLogin, Token, TenantSwitch, UserResponse
from app.services import AuthService
from app.models import User


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse)
async def register(
    user_data: UserRegister,
    session: AsyncSession = Depends(get_session),
):
    auth_service = AuthService(session)
    user = await auth_service.register_user(user_data)
    return user


@router.post("/login", response_model=Token)
async def login(
    login_data: UserLogin,
    session: AsyncSession = Depends(get_session),
):
    auth_service = AuthService(session)
    user = await auth_service.authenticate_user(login_data)
    tenant_ids = await auth_service.get_user_tenants(user.id)

    tenant_id = tenant_ids[0] if tenant_ids else None

    return await auth_service.create_tokens(user, tenant_id)


@router.post("/switch-tenant", response_model=Token)
async def switch_tenant(
    tenant_switch: TenantSwitch,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    auth_service = AuthService(session)
    return await auth_service.switch_tenant(current_user.id, tenant_switch.tenant_id)


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/my-tenants", response_model=List[UUID])
async def get_my_tenants(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    auth_service = AuthService(session)
    return await auth_service.get_user_tenants(current_user.id)
