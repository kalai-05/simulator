from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.simulation.enums import AIAction, TowerStatus

# Field names are deliberately aligned with the backend's *Create Pydantic
# DTOs / DB columns (app/schemas/traffic_log.py etc.), minus
# simulation_run_id — that identifier belongs to a persisted run and is
# attached by whatever layer bulk-ingests these records (see
# ResultsExporter / POST /simulations/{id}/traffic-logs).


@dataclass(frozen=True)
class TrafficRecord:
    base_station_id: uuid.UUID
    time_step: int
    recorded_at: datetime
    active_users: int
    prb_utilization_pct: float
    throughput_mbps: float


@dataclass(frozen=True)
class EnergyRecord:
    base_station_id: uuid.UUID
    time_step: int
    recorded_at: datetime
    power_watts: float
    energy_kwh: float
    power_state: TowerStatus


@dataclass(frozen=True)
class CarbonRecord:
    base_station_id: uuid.UUID
    time_step: int
    recorded_at: datetime
    grid_carbon_intensity_gco2_kwh: float
    co2_emitted_grams: float


@dataclass(frozen=True)
class AIDecisionRecord:
    base_station_id: uuid.UUID
    time_step: int
    recorded_at: datetime
    model_name: str
    model_version: str
    recommended_action: AIAction
    confidence_score: float
    predicted_load_pct: float
    reason: str
    applied: bool
