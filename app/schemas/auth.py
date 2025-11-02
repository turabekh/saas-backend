from pydantic import BaseModel, EmailStr
from typing import List, Optional
from uuid import UUID


class UserRegister(BaseModel):
    email: EmailStr
    username: str
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: UUID
    tenant_id: Optional[UUID] = None
    is_superadmin: bool = False


class TenantSwitch(BaseModel):
    tenant_id: UUID


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class EmailUpdate(BaseModel):
    new_email: EmailStr
    password: str


class UsernameUpdate(BaseModel):
    new_username: str
