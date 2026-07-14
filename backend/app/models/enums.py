from __future__ import annotations

from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    RESEARCHER = "researcher"
    VIEWER = "viewer"


class BaseStationType(str, Enum):
    MACRO = "macro"
    MICRO = "micro"
    PICO = "pico"
    FEMTO = "femto"


class BaseStationTechnology(str, Enum):
    FOUR_G = "4G"
    FIVE_G = "5G"
    SIX_G = "6G"


class BaseStationStatus(str, Enum):
    ACTIVE = "active"
    SLEEP = "sleep"
    OFF = "off"
    MAINTENANCE = "maintenance"


class PowerState(str, Enum):
    ACTIVE_FULL = "active_full"
    ACTIVE_LOW_POWER = "active_low_power"
    MICRO_SLEEP = "micro_sleep"
    DEEP_SLEEP = "deep_sleep"
    OFF = "off"


class SimulationStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AIAction(str, Enum):
    STAY_ACTIVE = "stay_active"
    REDUCE_POWER = "reduce_power"
    MICRO_SLEEP = "micro_sleep"
    DEEP_SLEEP = "deep_sleep"
    WAKE_UP = "wake_up"
    OFFLOAD_TRAFFIC = "offload_traffic"
