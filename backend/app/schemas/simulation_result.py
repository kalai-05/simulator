from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# float, not Decimal -- see app/schemas/base_station.py for why.


class SimulationResultUpsert(BaseModel):
    total_energy_kwh: float = Field(ge=0)
    total_co2_kg: float = Field(ge=0)
    baseline_energy_kwh: float | None = Field(default=None, ge=0)
    energy_saving_pct: float | None = None
    co2_saving_kg: float | None = None
    avg_prb_utilization_pct: float | None = Field(default=None, ge=0, le=100)
    sla_violations: int = Field(default=0, ge=0)


class SimulationResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    simulation_run_id: uuid.UUID
    total_energy_kwh: float
    total_co2_kg: float
    baseline_energy_kwh: float | None
    energy_saving_pct: float | None
    co2_saving_kg: float | None
    avg_prb_utilization_pct: float | None
    sla_violations: int
    generated_at: datetime
