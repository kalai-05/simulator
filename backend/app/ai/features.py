from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.ai.enums import Weather

FEATURE_NAMES = [
    "current_users",
    "traffic_load_pct",
    "hour_sin",
    "hour_cos",
    "weather_clear",
    "weather_cloudy",
    "weather_rain",
    "weather_storm",
]

_WEATHER_ORDER = [Weather.CLEAR, Weather.CLOUDY, Weather.RAIN, Weather.STORM]


@dataclass(frozen=True)
class ControllerSample:
    """One raw observation: exactly the four inputs the controller is
    specified to take — Current Users, Traffic Load, Time, Weather."""

    current_users: int
    traffic_load_pct: float
    hour_of_day: float
    weather: Weather


def to_feature_vector(sample: ControllerSample) -> list[float]:
    """Converts one raw sample into the numeric vector the scikit-learn
    models consume.

    Hour-of-day is cyclically encoded rather than passed as a raw 0-23.99
    number: 23:59 and 00:01 are a minute apart in reality but ~24 apart
    numerically, which would mislead a threshold-splitting model into
    treating late night and early morning as unrelated. Mapping the hour
    onto a point on the unit circle fixes that:

        hour_sin = sin(2*pi*hour/24)
        hour_cos = cos(2*pi*hour/24)

    (sin alone is not enough — hour=6 and hour=18 both give sin=0 but are
    opposite ends of the day; the pair (sin, cos) is a unique, continuous
    encoding of position on the 24-hour cycle.)

    Weather is one-hot encoded (one binary column per category) rather than
    a single ordinal severity number — even though the categories do have a
    natural clear < cloudy < rain < storm severity order — so the model
    isn't forced to assume the *effect* of weather on the decision is
    linear in that ordering. A tree-based model can still easily recover
    the ordering itself (e.g. a split on "is_storm" followed by one on
    "is_rain") if the data supports it.
    """
    hour_radians = 2 * math.pi * sample.hour_of_day / 24.0
    weather_onehot = [1.0 if sample.weather == w else 0.0 for w in _WEATHER_ORDER]
    return [
        float(sample.current_users),
        sample.traffic_load_pct,
        math.sin(hour_radians),
        math.cos(hour_radians),
        *weather_onehot,
    ]


def to_feature_matrix(samples: list[ControllerSample]) -> np.ndarray:
    return np.array([to_feature_vector(s) for s in samples], dtype=float)
