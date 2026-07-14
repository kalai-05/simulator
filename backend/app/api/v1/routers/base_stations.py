from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, Query, status

from app.api.v1.deps import get_base_station_service, get_current_user, require_roles
from app.models.base_station import BaseStation
from app.models.enums import BaseStationStatus, BaseStationType, UserRole
from app.models.user import User
from app.schemas.base_station import BaseStationCreate, BaseStationRead, BaseStationUpdate
from app.schemas.bulk import BulkImportResult
from app.schemas.common import PaginatedResponse
from app.services.base_station_service import BaseStationService

router = APIRouter(prefix="/base-stations", tags=["Base Stations"])


@router.get("", response_model=PaginatedResponse[BaseStationRead])
async def list_base_stations(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status_filter: BaseStationStatus | None = Query(None, alias="status"),
    station_type: BaseStationType | None = None,
    region: str | None = None,
    _: User = Depends(get_current_user),
    service: BaseStationService = Depends(get_base_station_service),
) -> PaginatedResponse[BaseStationRead]:
    stations, total = await service.list_stations(
        offset=offset,
        limit=limit,
        status=status_filter,
        station_type=station_type,
        region=region,
    )
    return PaginatedResponse[BaseStationRead](
        items=stations, total=total, offset=offset, limit=limit
    )


@router.post(
    "",
    response_model=BaseStationRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def create_base_station(
    payload: BaseStationCreate,
    current_user: User = Depends(get_current_user),
    service: BaseStationService = Depends(get_base_station_service),
) -> BaseStation:
    return await service.create(payload, created_by=current_user.id)


@router.post(
    "/bulk",
    response_model=BulkImportResult,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def bulk_import_base_stations(
    rows: list[dict[str, Any]] = Body(
        ..., description="Array of base-station objects to validate and insert."
    ),
    current_user: User = Depends(get_current_user),
    service: BaseStationService = Depends(get_base_station_service),
) -> BulkImportResult:
    """Import many base stations at once. Valid rows are inserted even if
    others fail; the response reports every rejected row and why (200, not 201,
    because the outcome is a mixed report rather than a single created resource)."""
    return await service.bulk_create(rows, created_by=current_user.id)


@router.get("/{base_station_id}", response_model=BaseStationRead)
async def get_base_station(
    base_station_id: uuid.UUID,
    _: User = Depends(get_current_user),
    service: BaseStationService = Depends(get_base_station_service),
) -> BaseStation:
    return await service.get(base_station_id)


@router.put(
    "/{base_station_id}",
    response_model=BaseStationRead,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def update_base_station(
    base_station_id: uuid.UUID,
    payload: BaseStationUpdate,
    service: BaseStationService = Depends(get_base_station_service),
) -> BaseStation:
    return await service.update(base_station_id, payload)


@router.delete(
    "/{base_station_id}",
    response_model=None,
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def delete_base_station(
    base_station_id: uuid.UUID, service: BaseStationService = Depends(get_base_station_service)
) -> None:
    await service.soft_delete(base_station_id)
