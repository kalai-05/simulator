from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import SimulationStatus


class SimulationRunCreate(BaseModel):
    name: str = Field(max_length=150)
    ai_enabled: bool = False
    seed: int = 42
    step_size_minutes: int = Field(default=15, gt=0, le=1440)
    horizon_hours: int = Field(default=24, gt=0, le=8760)
    scenario_config: dict[str, Any] = Field(default_factory=dict)


class SimulationRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    created_by: uuid.UUID | None
    ai_enabled: bool
    seed: int
    step_size_minutes: int
    horizon_hours: int
    scenario_config: dict[str, Any]
    status: SimulationStatus
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
