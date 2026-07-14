from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# float, not Decimal -- see app/schemas/base_station.py for why.


class TrafficLogCreate(BaseModel):
    base_station_id: uuid.UUID
    time_step: int = Field(ge=0)
    recorded_at: datetime
    active_users: int = Field(default=0, ge=0)
    prb_utilization_pct: float = Field(ge=0, le=100)
    throughput_mbps: float = Field(default=0.0, ge=0)


class TrafficLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    simulation_run_id: uuid.UUID
    base_station_id: uuid.UUID
    time_step: int
    recorded_at: datetime
    active_users: int
    prb_utilization_pct: float
    throughput_mbps: float
