from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import SimulationStatus
from app.models.simulation_run import SimulationRun
from app.repositories.base import BaseRepository


class SimulationRunRepository(BaseRepository[SimulationRun]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SimulationRun)

    async def list_runs(
        self, *, offset: int = 0, limit: int = 50, status: SimulationStatus | None = None
    ) -> list[SimulationRun]:
        stmt = select(SimulationRun)
        if status is not None:
            stmt = stmt.where(SimulationRun.status == status)
        stmt = stmt.order_by(SimulationRun.created_at.desc()).offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_runs(self, *, status: SimulationStatus | None = None) -> int:
        stmt = select(func.count()).select_from(SimulationRun)
        if status is not None:
            stmt = stmt.where(SimulationRun.status == status)
        result = await self.session.execute(stmt)
        return result.scalar_one()
