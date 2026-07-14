from __future__ import annotations

import uuid
from typing import Any, Generic

from pydantic import BaseModel

from app.core.exceptions import NotFoundException
from app.repositories.base import ModelType
from app.repositories.base_station_repository import BaseStationRepository
from app.repositories.simulation_run_repository import SimulationRunRepository
from app.repositories.telemetry_repository import TelemetryRepository
from app.schemas.bulk import BulkImportResult
from app.services.bulk_import import bulk_insert


class TelemetryService(Generic[ModelType]):
    """Generic ingest/query service for the per-time-step log tables.

    Instantiated once per model (TrafficLog, EnergyLog, CarbonLog,
    AIDecision) by the DI layer in app.api.v1.deps — they all share the same
    (simulation_run_id, base_station_id, time_step) shape and business rules,
    so one parametrized service replaces four near-identical ones.
    """

    def __init__(
        self,
        repository: TelemetryRepository[ModelType],
        run_repository: SimulationRunRepository,
        base_station_repository: BaseStationRepository,
    ) -> None:
        self.repository = repository
        self.run_repository = run_repository
        self.base_station_repository = base_station_repository

    async def _ensure_run_exists(self, simulation_run_id: uuid.UUID) -> None:
        if await self.run_repository.get(simulation_run_id) is None:
            raise NotFoundException("Simulation run not found")

    async def ingest(
        self, simulation_run_id: uuid.UUID, entries: list[dict[str, Any]]
    ) -> list[ModelType]:
        await self._ensure_run_exists(simulation_run_id)
        rows = [{**entry, "simulation_run_id": simulation_run_id} for entry in entries]
        return await self.repository.bulk_create(rows)

    async def bulk_import(
        self,
        simulation_run_id: uuid.UUID,
        rows: list[dict[str, Any]],
        schema: type[BaseModel],
    ) -> BulkImportResult:
        """Partial-success import of log rows for a run. Unlike ``ingest``
        (all-or-nothing, used by the engine), this validates each row against
        ``schema`` and inserts it in its own savepoint, so a bad base_station_id
        or a duplicate (run, station, time_step) rejects only that row while the
        rest of the file still lands."""
        await self._ensure_run_exists(simulation_run_id)

        def to_values(raw: Any) -> dict[str, Any]:
            payload = schema.model_validate(raw)
            return {**payload.model_dump(), "simulation_run_id": simulation_run_id}

        return await bulk_insert(
            self.repository.session, self.repository.model, rows, to_values=to_values
        )

    async def list_for_run(
        self,
        simulation_run_id: uuid.UUID,
        *,
        base_station_id: uuid.UUID | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> tuple[list[ModelType], int]:
        await self._ensure_run_exists(simulation_run_id)
        items = await self.repository.list_by_run(
            simulation_run_id, base_station_id=base_station_id, offset=offset, limit=limit
        )
        total = await self.repository.count_by_run(
            simulation_run_id, base_station_id=base_station_id
        )
        return items, total
