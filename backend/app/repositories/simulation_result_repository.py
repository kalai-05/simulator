from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.simulation_result import SimulationResult
from app.repositories.base import BaseRepository


class SimulationResultRepository(BaseRepository[SimulationResult]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SimulationResult)

    async def get_by_run(self, simulation_run_id: uuid.UUID) -> SimulationResult | None:
        stmt = select(SimulationResult).where(
            SimulationResult.simulation_run_id == simulation_run_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
