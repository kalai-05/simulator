from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# float, not Decimal -- see app/schemas/base_station.py for why.


class CarbonLogCreate(BaseModel):
    base_station_id: uuid.UUID
    energy_log_id: int | None = None
    time_step: int = Field(ge=0)
    recorded_at: datetime
    grid_carbon_intensity_gco2_kwh: float = Field(ge=0)
    co2_emitted_grams: float = Field(ge=0)


class CarbonLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    simulation_run_id: uuid.UUID
    base_station_id: uuid.UUID
    energy_log_id: int | None
    time_step: int
    recorded_at: datetime
    grid_carbon_intensity_gco2_kwh: float
    co2_emitted_grams: float
