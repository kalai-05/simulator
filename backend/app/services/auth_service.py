from __future__ import annotations

import uuid

from app.core.exceptions import ConflictException, UnauthorizedException
from app.core.security import (
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.token import Token
from app.schemas.user import UserCreate

# A precomputed hash of a throwaway password. When authentication fails
# because no user matched the email, we still run a bcrypt comparison against
# this so a "no such user" response takes the same time as a "wrong password"
# one — otherwise the timing difference leaks whether an email is registered.
_DUMMY_PASSWORD_HASH = hash_password("timing-attack-mitigation-placeholder")


class AuthService:
    def __init__(self, user_repository: UserRepository) -> None:
        self.user_repository = user_repository

    async def register(self, payload: UserCreate) -> User:
        existing = await self.user_repository.get_by_email(payload.email)
        if existing is not None:
            raise ConflictException("A user with this email already exists")

        return await self.user_repository.create(
            email=payload.email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            role=UserRole.VIEWER,
        )

    async def authenticate(self, email: str, password: str) -> User:
        user = await self.user_repository.get_by_email(email)
        # Always run a bcrypt comparison, even when the user is missing, so the
        # response time doesn't reveal whether the email exists.
        password_hash = user.password_hash if user is not None else _DUMMY_PASSWORD_HASH
        password_ok = verify_password(password, password_hash)
        if user is None or not password_ok:
            raise UnauthorizedException("Incorrect email or password")
        if not user.is_active:
            raise UnauthorizedException("This account has been deactivated")
        return user

    def issue_tokens(self, user: User) -> Token:
        subject = str(user.id)
        return Token(
            access_token=create_access_token(subject, user.role.value),
            refresh_token=create_refresh_token(subject, user.role.value),
        )

    async def login(self, email: str, password: str) -> Token:
        user = await self.authenticate(email, password)
        return self.issue_tokens(user)

    async def refresh(self, refresh_token: str) -> Token:
        payload = decode_token(refresh_token, TokenType.REFRESH)
        user = await self.user_repository.get(uuid.UUID(payload.sub))
        if user is None or not user.is_active or user.deleted_at is not None:
            raise UnauthorizedException("User no longer exists or is inactive")
        return self.issue_tokens(user)
