from __future__ import annotations

import math
import random

from app.ai.config import ControllerConfig, DataGenerationConfig
from app.ai.enums import TowerAction
from app.ai.features import ControllerSample
from app.ai.rule_based_controller import RuleBasedController


def generate_dataset(
    data_config: DataGenerationConfig,
    rule_config: ControllerConfig,
) -> tuple[list[ControllerSample], list[TowerAction]]:
    """Generates a synthetic, labelled dataset for training/evaluating the
    learned controllers.

    There is no historical telecom operations log to learn from here, so
    labels are bootstrapped from the Rule-Based AI itself — a standard
    technique (imitation learning / behaviour cloning) for warm-starting a
    learned policy from a known-correct expert before real deployment
    feedback is available. This is the same relationship
    AIDecisionEngine in app/simulation/ describes between itself and a
    future trained SleepDecisionClassifier.

    Feature generation, in order:

    1. hour_of_day ~ Uniform(0, 24) — full daily coverage.
    2. weather ~ Categorical(weather_probabilities) — storms sampled as
       rare events (3% by default), producing realistic class imbalance.
    3. traffic_load_pct — the same raised-cosine diurnal curve as
       app/simulation/traffic_generator.py, shifted by a weather-dependent
       load adjustment, plus Gaussian noise, clipped to [0, 100]:

           base_load  = L_base + L_amplitude * (1 + cos(2*pi*(hour-phi)/24)) / 2
           load       = clip(base_load + weather_bump[weather] + N(0, sigma), 0, 100)

    4. current_users — correlated with, but not collinear with,
       traffic_load_pct (independent Gaussian noise on top of a linear
       relationship), so the two features carry distinct information for
       the models to combine rather than one being redundant with the other:

           users = clip(round(load * users_per_pct_load + N(0, sigma_u)), 0, max_users)

    The true label is RuleBasedController.decide(...) on the noiseless
    features above. `label_noise_probability` of samples then have their
    label replaced with a uniformly random *other* class — see
    DataGenerationConfig for why.
    """
    rng = random.Random(data_config.random_seed)
    controller = RuleBasedController(rule_config)

    weather_choices = list(data_config.weather_probabilities.keys())
    weather_weights = list(data_config.weather_probabilities.values())

    samples: list[ControllerSample] = []
    labels: list[TowerAction] = []

    for _ in range(data_config.num_samples):
        hour = rng.uniform(0, 24)
        weather = rng.choices(weather_choices, weights=weather_weights, k=1)[0]

        phase = 2 * math.pi * (hour - data_config.diurnal_peak_hour) / 24.0
        base_load = data_config.diurnal_base_load_pct + data_config.diurnal_peak_amplitude_pct * (
            1 + math.cos(phase)
        ) / 2
        weather_bump = data_config.weather_load_adjustment_pct[weather]
        traffic_noise = rng.gauss(0.0, data_config.traffic_noise_std_pct)
        traffic_load_pct = min(100.0, max(0.0, base_load + weather_bump + traffic_noise))

        expected_users = traffic_load_pct * data_config.users_per_pct_load
        user_noise = rng.gauss(0.0, data_config.user_noise_std)
        current_users = min(
            data_config.max_users, max(0, round(expected_users + user_noise))
        )

        sample = ControllerSample(
            current_users=current_users,
            traffic_load_pct=round(traffic_load_pct, 2),
            hour_of_day=round(hour, 3),
            weather=weather,
        )
        true_label = controller.decide(
            sample.current_users, sample.traffic_load_pct, sample.hour_of_day, sample.weather
        )

        if rng.random() < data_config.label_noise_probability:
            other_actions = [a for a in TowerAction if a != true_label]
            label = rng.choice(other_actions)
        else:
            label = true_label

        samples.append(sample)
        labels.append(label)

    return samples, labels
