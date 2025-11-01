from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List
from uuid import UUID
from .base import BaseModel


class User(BaseModel, table=True):
    __tablename__ = "users"

    email: str = Field(max_length=255, unique=True, nullable=False, index=True)
    username: str = Field(max_length=255, unique=True, nullable=False, index=True)
    hashed_password: str = Field(nullable=False)
    is_active: bool = Field(default=True, nullable=False)
    is_superadmin: bool = Field(default=False, nullable=False)
