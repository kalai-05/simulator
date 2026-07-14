from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import ConflictException, NotFoundException
from app.models.enums import SimulationStatus
from app.models.simulation_result import SimulationResult
from app.models.simulation_run import SimulationRun
from app.repositories.simulation_result_repository import SimulationResultRepository
from app.repositories.simulation_run_repository import SimulationRunRepository
from app.schemas.bulk import BulkImportResult
from app.schemas.simulation_result import SimulationResultUpsert
from app.schemas.simulation_run import SimulationRunCreate
from app.services.bulk_import import bulk_insert


class SimulationService:
    def __init__(
        self,
        run_repository: SimulationRunRepository,
        result_repository: SimulationResultRepository,
    ) -> None:
        self.run_repository = run_repository
        self.result_repository = result_repository

    async def get(self, run_id: uuid.UUID) -> SimulationRun:
        run = await self.run_repository.get(run_id)
        if run is None:
            raise NotFoundException("Simulation run not found")
        return run

    async def list_runs(
        self, *, offset: int = 0, limit: int = 50, status: SimulationStatus | None = None
    ) -> tuple[list[SimulationRun], int]:
        runs = await self.run_repository.list_runs(offset=offset, limit=limit, status=status)
        total = await self.run_repository.count_runs(status=status)
        return runs, total

    async def create(self, payload: SimulationRunCreate, *, created_by: uuid.UUID) -> SimulationRun:
        return await self.run_repository.create(**payload.model_dump(), created_by=created_by)

    async def bulk_create(
        self, rows: list[dict[str, Any]], *, created_by: uuid.UUID
    ) -> BulkImportResult:
        """Import many run definitions with partial-success semantics; each row
        is validated against SimulationRunCreate just like single creation."""

        def to_values(raw: Any) -> dict[str, Any]:
            payload = SimulationRunCreate.model_validate(raw)
            return {**payload.model_dump(), "created_by": created_by}

        return await bulk_insert(
            self.run_repository.session, SimulationRun, rows, to_values=to_values
        )

    async def start(self, run_id: uuid.UUID) -> SimulationRun:
        run = await self.get(run_id)
        if run.status != SimulationStatus.PENDING:
            raise ConflictException(f"Run is '{run.status.value}', expected 'pending' to start")
        # Transitions run bookkeeping only. Stepping the network through time
        # (traffic -> AI decision -> power/CO2) is the pure-Python Simulation
        # Engine's job; this is its integration point, wired in as a
        # background task in a later phase.
        return await self.run_repository.update(
            run, {"status": SimulationStatus.RUNNING, "started_at": datetime.now(timezone.utc)}
        )

    async def stop(self, run_id: uuid.UUID) -> SimulationRun:
        run = await self.get(run_id)
        if run.status != SimulationStatus.RUNNING:
            raise ConflictException(f"Run is '{run.status.value}', expected 'running' to stop")
        return await self.run_repository.update(
            run,
            {"status": SimulationStatus.CANCELLED, "completed_at": datetime.now(timezone.utc)},
        )

    async def delete(self, run_id: uuid.UUID) -> None:
        run = await self.get(run_id)
        await self.run_repository.delete(run)

    async def get_results(self, run_id: uuid.UUID) -> SimulationResult:
        await self.get(run_id)
        result = await self.result_repository.get_by_run(run_id)
        if result is None:
            raise NotFoundException("This run has no results yet")
        return result

    async def upsert_results(
        self, run_id: uuid.UUID, payload: SimulationResultUpsert
    ) -> SimulationResult:
        await self.get(run_id)
        existing = await self.result_repository.get_by_run(run_id)
        if existing is not None:
            return await self.result_repository.update(existing, payload.model_dump())
        return await self.result_repository.create(simulation_run_id=run_id, **payload.model_dump())
