from __future__ import annotations

import uuid

from app.core.exceptions import NotFoundException
from app.repositories.aggregation_repository import AggregationRepository
from app.repositories.simulation_run_repository import SimulationRunRepository
from app.schemas.telemetry_summary import TelemetrySeries, TelemetrySummary


class AggregationService:
    def __init__(
        self,
        aggregation_repository: AggregationRepository,
        run_repository: SimulationRunRepository,
    ) -> None:
        self.repository = aggregation_repository
        self.run_repository = run_repository

    async def _ensure_run_exists(self, run_id: uuid.UUID) -> None:
        if await self.run_repository.get(run_id) is None:
            raise NotFoundException("Simulation run not found")

    async def summary(self, run_id: uuid.UUID) -> TelemetrySummary:
        await self._ensure_run_exists(run_id)

        total_kwh, avg_w, peak_w, min_w, energy_count, latest_step = (
            await self.repository.energy_summary(run_id)
        )

        active_towers = sleeping_towers = 0
        current_power = 0.0
        if latest_step is not None:
            active_towers, sleeping_towers, current_power = (
                await self.repository.energy_snapshot(run_id, latest_step)
            )

        co2_g, avg_intensity, min_intensity, max_intensity, carbon_count = (
            await self.repository.carbon_summary(run_id)
        )

        return TelemetrySummary(
            total_energy_kwh=float(total_kwh),
            avg_power_watts=float(avg_w),
            peak_power_watts=float(peak_w),
            min_power_watts=float(min_w),
            energy_reading_count=int(energy_count),
            power_state_breakdown=await self.repository.power_state_breakdown(run_id),
            total_co2_kg=float(co2_g) / 1000.0,
            avg_intensity_gco2_kwh=float(avg_intensity),
            min_intensity_gco2_kwh=float(min_intensity),
            max_intensity_gco2_kwh=float(max_intensity),
            carbon_reading_count=int(carbon_count),
            latest_step=latest_step,
            active_towers=int(active_towers),
            sleeping_towers=int(sleeping_towers),
            current_users=await self.repository.current_users(run_id),
            current_power_watts=float(current_power),
            ai_action_counts=await self.repository.ai_action_counts(run_id),
        )

    async def series(self, run_id: uuid.UUID) -> TelemetrySeries:
        await self._ensure_run_exists(run_id)
        traffic, power, co2, intensity = await self.repository.per_step_series(run_id)

        # Union of every step that appears in any table, so a step present in
        # one series but not another still lines up (missing => 0).
        steps = sorted(set(traffic) | set(power) | set(co2) | set(intensity))
        return TelemetrySeries(
            steps=steps,
            traffic_users=[int(traffic.get(s, 0)) for s in steps],
            power_watts=[power.get(s, 0.0) for s in steps],
            co2_grams=[co2.get(s, 0.0) for s in steps],
            grid_intensity=[intensity.get(s, 0.0) for s in steps],
        )
