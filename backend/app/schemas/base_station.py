from __future__ import annotations

import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import BaseStationStatus, BaseStationTechnology, BaseStationType

# Numeric fields are `float` here, not `Decimal` — the ORM/DB layer stores
# them as NUMERIC (see app/models/base_station.py), which is the right type
# for storage precision, but Pydantic v2 serializes `Decimal` as a JSON
# *string* by default (to avoid float rounding), which silently breaks any
# API consumer that expects a JSON number (e.g. arithmetic in the Angular
# frontend). `float` keeps the wire format a real JSON number.


class BaseStationCreate(BaseModel):
    name: str = Field(max_length=150)
    station_type: BaseStationType
    technology: BaseStationTechnology = BaseStationTechnology.SIX_G
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    max_tx_power_w: float = Field(gt=0)
    min_tx_power_w: float = Field(ge=0)
    coverage_radius_m: float = Field(default=500.0, gt=0)
    region: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def check_power_range(self) -> Self:
        if self.min_tx_power_w > self.max_tx_power_w:
            raise ValueError("min_tx_power_w must be <= max_tx_power_w")
        return self


class BaseStationUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    station_type: BaseStationType | None = None
    technology: BaseStationTechnology | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    max_tx_power_w: float | None = Field(default=None, gt=0)
    min_tx_power_w: float | None = Field(default=None, ge=0)
    coverage_radius_m: float | None = Field(default=None, gt=0)
    status: BaseStationStatus | None = None
    region: str | None = Field(default=None, max_length=100)


class BaseStationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    station_type: BaseStationType
    technology: BaseStationTechnology
    latitude: float
    longitude: float
    max_tx_power_w: float
    min_tx_power_w: float
    coverage_radius_m: float
    status: BaseStationStatus
    region: str | None
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
