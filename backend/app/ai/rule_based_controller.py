from __future__ import annotations

from app.ai.config import ControllerConfig
from app.ai.enums import TowerAction, Weather


class RuleBasedController:
    """A deterministic, fully-explainable baseline controller — and the
    ground-truth policy the synthetic training dataset is labelled from
    (see data_generator.py).

    Deliberately does NOT use `hour_of_day` in its logic, even though it
    accepts it for interface parity with the learned models. This is
    intentional, not an oversight: a hand-written rule-based system rarely
    bothers encoding a full daily schedule explicitly — it reacts to what
    it can directly observe right now (load, users, weather), not to the
    clock. Time is included in the *input* feature set specifically so
    docs/AI_CONTROLLER.md can ask "do the learned models discover and
    exploit the time-of-day <-> load correlation this rule cannot access?"
    — their feature_importances_ answer that directly.
    """

    def __init__(self, config: ControllerConfig):
        self.config = config

    def decide(
        self,
        current_users: int,
        traffic_load_pct: float,
        hour_of_day: float,
        weather: Weather,
    ) -> TowerAction:
        cfg = self.config
        del hour_of_day  # accepted for interface parity only; see class docstring

        # Higher-frequency 6G bands suffer significant rain/atmospheric
        # attenuation, so the coverage margin that lets a station safely
        # sleep under clear skies is smaller under bad weather. Rather than
        # gate one narrow edge case, this *lowers the effective sleep
        # threshold* — bad weather makes SLEEP harder to qualify for across
        # the whole traffic range, not just at one boundary, so a storm
        # visibly shifts the decision even at traffic levels well inside
        # the normal clear-weather sleep band.
        effective_sleep_threshold_pct = cfg.sleep_threshold_pct
        if weather == Weather.STORM:
            effective_sleep_threshold_pct = max(
                0.0, cfg.sleep_threshold_pct - cfg.storm_sleep_threshold_reduction_pct
            )
        elif weather == Weather.RAIN:
            effective_sleep_threshold_pct = max(
                0.0, cfg.sleep_threshold_pct - cfg.rain_sleep_threshold_reduction_pct
            )

        # No demand, and conditions aren't volatile: safe to fully power
        # down. OFF is the slowest state to reverse, so it's withheld
        # during rain/storms even at zero current load, in case conditions
        # (and demand) change quickly.
        no_demand = current_users == 0 and traffic_load_pct < cfg.off_threshold_pct
        if no_demand and weather not in (Weather.RAIN, Weather.STORM):
            return TowerAction.OFF

        if traffic_load_pct < effective_sleep_threshold_pct:
            return TowerAction.SLEEP

        return TowerAction.ON
