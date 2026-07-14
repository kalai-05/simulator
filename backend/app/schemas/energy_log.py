from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import PowerState

# float, not Decimal -- see app/schemas/base_station.py for why (Pydantic v2
# serializes Decimal as a JSON string by default, which breaks numeric API
# consumers).


class EnergyLogCreate(BaseModel):
    base_station_id: uuid.UUID
    time_step: int = Field(ge=0)
    recorded_at: datetime
    power_watts: float = Field(ge=0)
    energy_kwh: float = Field(ge=0)
    power_state: PowerState


class EnergyLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    simulation_run_id: uuid.UUID
    base_station_id: uuid.UUID
    time_step: int
    recorded_at: datetime
    power_watts: float
    energy_kwh: float
    power_state: PowerState
