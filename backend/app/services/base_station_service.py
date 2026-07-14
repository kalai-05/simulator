from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import NotFoundException
from app.models.base_station import BaseStation
from app.models.enums import BaseStationStatus, BaseStationType
from app.repositories.base_station_repository import BaseStationRepository
from app.schemas.base_station import BaseStationCreate, BaseStationUpdate
from app.schemas.bulk import BulkImportResult
from app.services.bulk_import import bulk_insert


class BaseStationService:
    def __init__(self, repository: BaseStationRepository) -> None:
        self.repository = repository

    async def get(self, base_station_id: uuid.UUID) -> BaseStation:
        station = await self.repository.get(base_station_id)
        if station is None or station.deleted_at is not None:
            raise NotFoundException("Base station not found")
        return station

    async def list_stations(
        self,
        *,
        offset: int = 0,
        limit: int = 50,
        status: BaseStationStatus | None = None,
        station_type: BaseStationType | None = None,
        region: str | None = None,
    ) -> tuple[list[BaseStation], int]:
        stations = await self.repository.list_active(
            offset=offset, limit=limit, status=status, station_type=station_type, region=region
        )
        total = await self.repository.count_active(
            status=status, station_type=station_type, region=region
        )
        return stations, total

    async def create(self, payload: BaseStationCreate, *, created_by: uuid.UUID) -> BaseStation:
        return await self.repository.create(**payload.model_dump(), created_by=created_by)

    async def bulk_create(
        self, rows: list[dict[str, Any]], *, created_by: uuid.UUID
    ) -> BulkImportResult:
        """Validate and insert many stations with partial-success semantics —
        each row is validated against BaseStationCreate exactly like the
        single-create path, so the same rules (power range, coordinate bounds)
        apply on import."""

        def to_values(raw: Any) -> dict[str, Any]:
            payload = BaseStationCreate.model_validate(raw)
            return {**payload.model_dump(), "created_by": created_by}

        return await bulk_insert(
            self.repository.session, BaseStation, rows, to_values=to_values
        )

    async def update(self, base_station_id: uuid.UUID, payload: BaseStationUpdate) -> BaseStation:
        station = await self.get(base_station_id)
        updates = payload.model_dump(exclude_unset=True)
        return await self.repository.update(station, updates)

    async def soft_delete(self, base_station_id: uuid.UUID) -> None:
        station = await self.get(base_station_id)
        await self.repository.update(station, {"deleted_at": datetime.now(timezone.utc)})
