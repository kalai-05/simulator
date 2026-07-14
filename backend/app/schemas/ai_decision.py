from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AIAction

# float, not Decimal -- see app/schemas/base_station.py for why.


class AIDecisionCreate(BaseModel):
    base_station_id: uuid.UUID
    time_step: int = Field(ge=0)
    recorded_at: datetime
    model_name: str = Field(max_length=100)
    model_version: str = Field(max_length=50)
    recommended_action: AIAction
    confidence_score: float = Field(ge=0, le=1)
    predicted_load_pct: float | None = Field(default=None, ge=0, le=100)
    expected_energy_saving_kwh: float | None = None
    applied: bool = True
    reason: str | None = None


class AIDecisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    simulation_run_id: uuid.UUID
    base_station_id: uuid.UUID
    time_step: int
    recorded_at: datetime
    model_name: str
    model_version: str
    recommended_action: AIAction
    confidence_score: float
    predicted_load_pct: float | None
    expected_energy_saving_kwh: float | None
    applied: bool
    reason: str | None
