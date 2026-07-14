from __future__ import annotations

from enum import Enum


class TowerAction(str, Enum):
    """The controller's output space — deliberately coarser than the
    simulation engine's 5-state TowerStatus (app/simulation/enums.py):
    ON = normal full operation; SLEEP = fast-reversible low-power standby;
    OFF = full shutdown, reserved for zero-demand, weather-permitting
    conditions since it's the slowest state to recover from.
    """

    ON = "on"
    OFF = "off"
    SLEEP = "sleep"


class Weather(str, Enum):
    CLEAR = "clear"
    CLOUDY = "cloudy"
    RAIN = "rain"
    STORM = "storm"
