from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    """Body of POST /auth/register request."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(..., description="User's email address")
    password: str = Field(min_length=8, max_length=128, description="User's password")


class UserRead(BaseModel):
    """A user as the API returns it. Deliberately does not include the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: str
    created_at: datetime
    updated_at: datetime
