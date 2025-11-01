from sqlmodel import SQLModel, Field
from datetime import datetime
from uuid import UUID, uuid4


class TimestampMixin(SQLModel):
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class BaseModel(TimestampMixin):
    id: UUID = Field(default_factory=uuid4, primary_key=True)
