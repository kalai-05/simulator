from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.deps import get_current_user, get_user_service, require_roles
from app.core.exceptions import ForbiddenException
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserRead, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "",
    response_model=PaginatedResponse[UserRead],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def list_users(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    user_service: UserService = Depends(get_user_service),
) -> PaginatedResponse[UserRead]:
    users, total = await user_service.list_users(offset=offset, limit=limit)
    return PaginatedResponse[UserRead](items=users, total=total, offset=offset, limit=limit)


@router.get("/{user_id}", response_model=UserRead)
async def get_user(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
) -> User:
    if user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ForbiddenException("You may only view your own profile")
    return await user_service.get(user_id)


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
) -> User:
    """Self-service profile edits are allowed; changing role/is_active
    requires an admin (enforced in UserService.update)."""
    return await user_service.update(user_id, payload, acting_user=current_user)


@router.delete(
    "/{user_id}",
    response_model=None,
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def deactivate_user(
    user_id: uuid.UUID, user_service: UserService = Depends(get_user_service)
) -> None:
    await user_service.deactivate(user_id)
