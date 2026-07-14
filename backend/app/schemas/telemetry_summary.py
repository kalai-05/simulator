from __future__ import annotations

from pydantic import BaseModel

# float, not Decimal -- see app/schemas/base_station.py for why.


class TelemetrySummary(BaseModel):
    """Pre-aggregated KPIs for one run, computed in SQL so the client fetches a
    few numbers instead of every telemetry row. Replaces the fetch-all-rows +
    reduce-in-the-browser path the dashboards previously used."""

    # Energy
    total_energy_kwh: float
    avg_power_watts: float
    peak_power_watts: float
    min_power_watts: float
    energy_reading_count: int
    power_state_breakdown: dict[str, int]

    # Carbon
    total_co2_kg: float
    avg_intensity_gco2_kwh: float
    min_intensity_gco2_kwh: float
    max_intensity_gco2_kwh: float
    carbon_reading_count: int

    # Latest-step fleet snapshot (the "current" KPI cards)
    latest_step: int | None
    active_towers: int
    sleeping_towers: int
    current_users: int
    current_power_watts: float

    # AI decisions
    ai_action_counts: dict[str, int]


class TelemetrySeries(BaseModel):
    """Per-time-step fleet aggregates for the time-series charts. Every list is
    aligned to `steps` (same length, same order)."""

    steps: list[int]
    traffic_users: list[int]
    power_watts: list[float]
    co2_grams: list[float]
    grid_intensity: list[float]
