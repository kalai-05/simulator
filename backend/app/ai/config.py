from __future__ import annotations

from dataclasses import dataclass, field

from app.ai.enums import Weather


@dataclass(frozen=True)
class ControllerConfig:
    """Thresholds for the Rule-Based AI — and therefore the ground-truth
    policy the learned models are trained to approximate (see
    data_generator.py)."""

    off_threshold_pct: float = 2.0
    sleep_threshold_pct: float = 15.0
    # Bad weather *lowers* the effective sleep threshold (making SLEEP
    # harder to qualify for), rather than only gating one narrow edge case
    # — see RuleBasedController for the reasoning.
    rain_sleep_threshold_reduction_pct: float = 5.0
    storm_sleep_threshold_reduction_pct: float = 12.0


@dataclass(frozen=True)
class DataGenerationConfig:
    """Parameters for the synthetic training/test dataset. See
    docs/AI_CONTROLLER.md for how each was chosen."""

    num_samples: int = 10_000
    random_seed: int = 42
    test_size: float = 0.2

    # Diurnal traffic curve — the same raised-cosine shape used in
    # app/simulation/traffic_generator.py, reproduced here so this package
    # stays self-contained rather than importing across the simulation/AI
    # boundary.
    diurnal_base_load_pct: float = 5.0
    diurnal_peak_amplitude_pct: float = 65.0
    diurnal_peak_hour: float = 18.0
    traffic_noise_std_pct: float = 6.0

    # current_users ~= traffic_load_pct * users_per_pct_load, plus noise.
    users_per_pct_load: float = 3.0
    user_noise_std: float = 5.0
    max_users: int = 500

    # Fraction of samples whose label is replaced with a random *other*
    # class, representing real operational exceptions (manual overrides,
    # maintenance holds, measurement error) the idealised rule cannot
    # anticipate. Caps the accuracy any model — including a perfect
    # reimplementation of the rule itself — can achieve at ~(1 - this).
    label_noise_probability: float = 0.05

    weather_probabilities: dict[Weather, float] = field(
        default_factory=lambda: {
            Weather.CLEAR: 0.55,
            Weather.CLOUDY: 0.30,
            Weather.RAIN: 0.12,
            Weather.STORM: 0.03,
        }
    )
    # Bad weather nudges load upward: more people stay indoors on
    # fixed/residential broadband rather than out and about on mobile data,
    # a modest but real net effect on macro-cell load.
    weather_load_adjustment_pct: dict[Weather, float] = field(
        default_factory=lambda: {
            Weather.CLEAR: 0.0,
            Weather.CLOUDY: 1.0,
            Weather.RAIN: 4.0,
            Weather.STORM: 7.0,
        }
    )
