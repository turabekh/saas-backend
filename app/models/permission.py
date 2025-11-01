from sqlmodel import SQLModel, Field
from .base import BaseModel


class Permission(BaseModel, table=True):
    __tablename__ = "permissions"

    name: str = Field(max_length=100, unique=True, nullable=False, index=True)
    description: str = Field(max_length=255, nullable=False)
    resource: str = Field(max_length=50, nullable=False)
    action: str = Field(max_length=50, nullable=False)
