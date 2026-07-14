from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base_station import BaseStation
from app.models.enums import BaseStationStatus, BaseStationType
from app.repositories.base import BaseRepository


class BaseStationRepository(BaseRepository[BaseStation]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, BaseStation)

    def _filtered(
        self,
        stmt,
        *,
        status: BaseStationStatus | None,
        station_type: BaseStationType | None,
        region: str | None,
    ):
        stmt = stmt.where(BaseStation.deleted_at.is_(None))
        if status is not None:
            stmt = stmt.where(BaseStation.status == status)
        if station_type is not None:
            stmt = stmt.where(BaseStation.station_type == station_type)
        if region is not None:
            stmt = stmt.where(BaseStation.region == region)
        return stmt

    async def list_active(
        self,
        *,
        offset: int = 0,
        limit: int = 50,
        status: BaseStationStatus | None = None,
        station_type: BaseStationType | None = None,
        region: str | None = None,
    ) -> list[BaseStation]:
        stmt = self._filtered(
            select(BaseStation), status=status, station_type=station_type, region=region
        )
        stmt = stmt.order_by(BaseStation.created_at.desc()).offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_active(
        self,
        *,
        status: BaseStationStatus | None = None,
        station_type: BaseStationType | None = None,
        region: str | None = None,
    ) -> int:
        stmt = self._filtered(
            select(func.count()).select_from(BaseStation),
            status=status,
            station_type=station_type,
            region=region,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()
