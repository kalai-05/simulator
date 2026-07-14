from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import UserRole

# bcrypt only hashes the first 72 *bytes* of a password and silently ignores
# the rest, so a 128-char limit would give users a false sense of security
# (two passwords sharing their first 72 bytes would be interchangeable). Cap
# at 72 bytes and reject anything longer with a clear error instead.
_BCRYPT_MAX_PASSWORD_BYTES = 72


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str | None = Field(default=None, max_length=150)

    @field_validator("password")
    @classmethod
    def password_within_bcrypt_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > _BCRYPT_MAX_PASSWORD_BYTES:
            raise ValueError(
                f"Password must be at most {_BCRYPT_MAX_PASSWORD_BYTES} bytes long"
            )
        return value


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    role: UserRole | None = None
    is_active: bool | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str | None
    role: UserRole
    is_active: bool
    created_at: datetime
