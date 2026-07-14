from __future__ import annotations

from enum import Enum


class StationType(str, Enum):
    MACRO = "macro"
    MICRO = "micro"
    PICO = "pico"
    FEMTO = "femto"


class TowerStatus(str, Enum):
    """Mirrors the `power_state` values in the FastAPI backend's database
    schema (database/init/schema.sql), so records exported by this engine
    can be posted straight to the ingest API without translation — while
    this package itself stays free of any DB/web dependency.
    """

    ACTIVE_FULL = "active_full"
    ACTIVE_LOW_POWER = "active_low_power"
    MICRO_SLEEP = "micro_sleep"
    DEEP_SLEEP = "deep_sleep"
    OFF = "off"


class AIAction(str, Enum):
    """Mirrors the backend's `ai_action` enum values."""

    STAY_ACTIVE = "stay_active"
    REDUCE_POWER = "reduce_power"
    MICRO_SLEEP = "micro_sleep"
    DEEP_SLEEP = "deep_sleep"
    WAKE_UP = "wake_up"
    OFFLOAD_TRAFFIC = "offload_traffic"
