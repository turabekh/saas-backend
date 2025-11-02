from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_auth_service
from app.core.rate_limit import limiter
from app.schemas import (
    UserRegister,
    UserLogin,
    Token,
    TenantSwitch,
    UserResponse,
    PasswordResetRequest,
    PasswordResetConfirm,
    PasswordChange,
    EmailUpdate,
    UsernameUpdate,
)
from app.services import AuthService
from app.models import User


router = APIRouter(prefix="/auth", tags=["Authentication"])


def get_client_ip(request: Request) -> str:
    """Get client IP from request"""
    if forwarded := request.headers.get("X-Forwarded-For"):
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=UserResponse)
@limiter.limit("5/hour")
async def register(
    request: Request,
    user_data: UserRegister,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Register a new user"""
    ip_address = get_client_ip(request)
    user = await auth_service.register_user(user_data, ip_address)
    return user


@router.post("/login", response_model=Token)
@limiter.limit("10/minute")
async def login(
    request: Request,
    login_data: UserLogin,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Login and get access token"""
    ip_address = get_client_ip(request)
    user_agent = request.headers.get("User-Agent", "unknown")

    user = await auth_service.authenticate_user(login_data, ip_address, user_agent)
    tenant_ids = await auth_service.get_user_tenants(user.id)

    tenant_id = tenant_ids[0] if tenant_ids else None

    return await auth_service.create_tokens(user, tenant_id)


@router.post("/switch-tenant", response_model=Token)
@limiter.limit("20/minute")
async def switch_tenant(
    request: Request,
    tenant_switch: TenantSwitch,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    """Switch to a different tenant"""
    ip_address = get_client_ip(request)
    return await auth_service.switch_tenant(current_user, tenant_switch.tenant_id, ip_address)


@router.get("/me", response_model=UserResponse)
@limiter.limit("30/minute")
async def get_me(request: Request, current_user: User = Depends(get_current_user)):
    """Get current user information"""
    return current_user


@router.get("/my-tenants", response_model=List[UUID])
@limiter.limit("30/minute")
async def get_my_tenants(
    request: Request,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    """Get list of tenants the current user belongs to"""
    return await auth_service.get_user_tenants(current_user.id)


@router.post("/password-reset-request")
@limiter.limit("3/hour")
async def request_password_reset(
    request: Request,
    request_data: PasswordResetRequest,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Request a password reset link"""
    ip_address = get_client_ip(request)
    await auth_service.request_password_reset(request_data.email, ip_address)
    return {"message": "If the email exists, a reset link has been sent"}


@router.post("/password-reset-confirm", response_model=UserResponse)
async def confirm_password_reset(
    request: Request,
    reset_data: PasswordResetConfirm,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Confirm password reset with token"""
    ip_address = get_client_ip(request)
    user = await auth_service.reset_password(reset_data.token, reset_data.new_password, ip_address)
    return user


@router.post("/password-change", response_model=UserResponse)
async def change_password(
    request: Request,
    password_data: PasswordChange,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    """Change password (requires current password)"""
    ip_address = get_client_ip(request)
    user = await auth_service.change_password(
        current_user,
        password_data.current_password,
        password_data.new_password,
        ip_address,
    )
    return user


@router.put("/email", response_model=UserResponse)
async def update_email(
    request: Request,
    email_data: EmailUpdate,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    """Update email address"""
    ip_address = get_client_ip(request)
    user = await auth_service.update_email(
        current_user,
        email_data.new_email,
        email_data.password,
        ip_address,
    )
    return user


@router.put("/username", response_model=UserResponse)
async def update_username(
    request: Request,
    username_data: UsernameUpdate,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    """Update username"""
    ip_address = get_client_ip(request)
    user = await auth_service.update_username(current_user, username_data.new_username, ip_address)
    return user
