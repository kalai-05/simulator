from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import case, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_decision import AIDecision
from app.models.carbon_log import CarbonLog
from app.models.energy_log import EnergyLog
from app.models.enums import PowerState
from app.models.traffic_log import TrafficLog

_ACTIVE_STATES = (PowerState.ACTIVE_FULL, PowerState.ACTIVE_LOW_POWER)
_SLEEP_STATES = (PowerState.MICRO_SLEEP, PowerState.DEEP_SLEEP)


class AggregationRepository:
    """Read-only SQL aggregation over the telemetry tables. Each method is a
    single indexed GROUP BY / aggregate, so summarising a run is a handful of
    millisecond queries rather than streaming tens of thousands of rows to the
    client. All queries are scoped to one simulation_run_id."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def energy_summary(self, run_id: uuid.UUID) -> Any:
        """Returns (total_kwh, avg_w, peak_w, min_w, count, latest_step)."""
        stmt = select(
            func.coalesce(func.sum(EnergyLog.energy_kwh), 0),
            func.coalesce(func.avg(EnergyLog.power_watts), 0),
            func.coalesce(func.max(EnergyLog.power_watts), 0),
            func.coalesce(func.min(EnergyLog.power_watts), 0),
            func.count(),
            func.max(EnergyLog.time_step),
        ).where(EnergyLog.simulation_run_id == run_id)
        return (await self.session.execute(stmt)).one()

    async def energy_snapshot(self, run_id: uuid.UUID, step: int) -> Any:
        """Fleet snapshot at one step: (active_towers, sleeping_towers, power_w)."""
        stmt = select(
            func.count(distinct(case((EnergyLog.power_state.in_(_ACTIVE_STATES), EnergyLog.base_station_id)))),
            func.count(distinct(case((EnergyLog.power_state.in_(_SLEEP_STATES), EnergyLog.base_station_id)))),
            func.coalesce(func.sum(EnergyLog.power_watts), 0),
        ).where(EnergyLog.simulation_run_id == run_id, EnergyLog.time_step == step)
        return (await self.session.execute(stmt)).one()

    async def power_state_breakdown(self, run_id: uuid.UUID) -> dict[str, int]:
        stmt = (
            select(EnergyLog.power_state, func.count())
            .where(EnergyLog.simulation_run_id == run_id)
            .group_by(EnergyLog.power_state)
        )
        rows = (await self.session.execute(stmt)).all()
        return {_enum_value(state): count for state, count in rows}

    async def carbon_summary(self, run_id: uuid.UUID) -> Any:
        """Returns (total_grams, avg_intensity, min_intensity, max_intensity, count)."""
        stmt = select(
            func.coalesce(func.sum(CarbonLog.co2_emitted_grams), 0),
            func.coalesce(func.avg(CarbonLog.grid_carbon_intensity_gco2_kwh), 0),
            func.coalesce(func.min(CarbonLog.grid_carbon_intensity_gco2_kwh), 0),
            func.coalesce(func.max(CarbonLog.grid_carbon_intensity_gco2_kwh), 0),
            func.count(),
        ).where(CarbonLog.simulation_run_id == run_id)
        return (await self.session.execute(stmt)).one()

    async def current_users(self, run_id: uuid.UUID) -> int:
        """Sum of active users at the latest traffic step."""
        latest_step = (
            select(func.max(TrafficLog.time_step))
            .where(TrafficLog.simulation_run_id == run_id)
            .scalar_subquery()
        )
        stmt = select(func.coalesce(func.sum(TrafficLog.active_users), 0)).where(
            TrafficLog.simulation_run_id == run_id,
            TrafficLog.time_step == latest_step,
        )
        return int((await self.session.execute(stmt)).scalar_one())

    async def ai_action_counts(self, run_id: uuid.UUID) -> dict[str, int]:
        stmt = (
            select(AIDecision.recommended_action, func.count())
            .where(AIDecision.simulation_run_id == run_id)
            .group_by(AIDecision.recommended_action)
        )
        rows = (await self.session.execute(stmt)).all()
        return {_enum_value(action): count for action, count in rows}

    async def _sum_by_step(self, model: Any, value_column: Any, run_id: uuid.UUID) -> dict[int, float]:
        stmt = (
            select(model.time_step, func.sum(value_column))
            .where(model.simulation_run_id == run_id)
            .group_by(model.time_step)
        )
        rows = (await self.session.execute(stmt)).all()
        return {int(step): float(value) for step, value in rows}

    async def _avg_by_step(self, model: Any, value_column: Any, run_id: uuid.UUID) -> dict[int, float]:
        stmt = (
            select(model.time_step, func.avg(value_column))
            .where(model.simulation_run_id == run_id)
            .group_by(model.time_step)
        )
        rows = (await self.session.execute(stmt)).all()
        return {int(step): float(value) for step, value in rows}

    async def per_step_series(
        self, run_id: uuid.UUID
    ) -> tuple[dict[int, float], dict[int, float], dict[int, float], dict[int, float]]:
        """Per-step maps: (traffic_users, power_watts, co2_grams, grid_intensity)."""
        traffic = await self._sum_by_step(TrafficLog, TrafficLog.active_users, run_id)
        power = await self._sum_by_step(EnergyLog, EnergyLog.power_watts, run_id)
        co2 = await self._sum_by_step(CarbonLog, CarbonLog.co2_emitted_grams, run_id)
        intensity = await self._avg_by_step(CarbonLog, CarbonLog.grid_carbon_intensity_gco2_kwh, run_id)
        return traffic, power, co2, intensity


def _enum_value(value: Any) -> str:
    """SQLAlchemy may hand back the Enum member or its raw string depending on
    the column config; normalise to the string value either way."""
    return value.value if hasattr(value, "value") else str(value)
