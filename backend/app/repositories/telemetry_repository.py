from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select

from app.repositories.base import BaseRepository, ModelType


class TelemetryRepository(BaseRepository[ModelType]):
    """Shared query surface for the per-time-step log tables (TrafficLog,
    EnergyLog, CarbonLog, AIDecision) — they all key off
    (simulation_run_id, base_station_id, time_step), so one generic
    repository is instantiated per model instead of four near-duplicate
    classes.
    """

    async def list_by_run(
        self,
        simulation_run_id: uuid.UUID,
        *,
        base_station_id: uuid.UUID | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> list[ModelType]:
        stmt = select(self.model).where(self.model.simulation_run_id == simulation_run_id)
        if base_station_id is not None:
            stmt = stmt.where(self.model.base_station_id == base_station_id)
        stmt = stmt.order_by(self.model.time_step.asc()).offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_run(
        self, simulation_run_id: uuid.UUID, *, base_station_id: uuid.UUID | None = None
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(self.model)
            .where(self.model.simulation_run_id == simulation_run_id)
        )
        if base_station_id is not None:
            stmt = stmt.where(self.model.base_station_id == base_station_id)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def bulk_create(self, rows: list[dict[str, Any]]) -> list[ModelType]:
        objects = [self.model(**row) for row in rows]
        self.session.add_all(objects)
        await self.session.flush()
        for obj in objects:
            await self.session.refresh(obj)
        return objects
