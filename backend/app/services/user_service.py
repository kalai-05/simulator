from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserUpdate


class UserService:
    def __init__(self, user_repository: UserRepository) -> None:
        self.user_repository = user_repository

    async def get(self, user_id: uuid.UUID) -> User:
        user = await self.user_repository.get(user_id)
        if user is None or user.deleted_at is not None:
            raise NotFoundException("User not found")
        return user

    async def list_users(self, *, offset: int = 0, limit: int = 50) -> tuple[list[User], int]:
        # Exclude soft-deleted (deactivated) accounts — get()/get_by_email
        # already filter them out, so the list must stay consistent.
        users = await self.user_repository.list_active(offset=offset, limit=limit)
        total = await self.user_repository.count_active()
        return users, total

    async def update(self, user_id: uuid.UUID, payload: UserUpdate, *, acting_user: User) -> User:
        target = await self.get(user_id)

        is_self = target.id == acting_user.id
        is_admin = acting_user.role == UserRole.ADMIN

        if not is_self and not is_admin:
            raise ForbiddenException("You may only update your own profile")

        updates = payload.model_dump(exclude_unset=True)
        if ("role" in updates or "is_active" in updates) and not is_admin:
            raise ForbiddenException("Only an administrator can change role or active status")

        return await self.user_repository.update(target, updates)

    async def deactivate(self, user_id: uuid.UUID) -> None:
        target = await self.get(user_id)
        await self.user_repository.update(
            target, {"is_active": False, "deleted_at": datetime.now(timezone.utc)}
        )
