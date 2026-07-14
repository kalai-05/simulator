from __future__ import annotations

from dataclasses import dataclass

from app.simulation.base_station import BaseStation
from app.simulation.config import SimulationConfig
from app.simulation.enums import AIAction, TowerStatus

# Progressive sleep ladder: each decision moves at most one rung, so a
# station never jumps straight from full power to deep sleep in a single
# step — which would risk an abrupt coverage hole if traffic rebounded
# before the next decision point. Reaching fully OFF is treated as an
# administrative/maintenance action, not something this automatic policy
# does on its own — OFF stations are simply skipped by NetworkSimulator.
_SLEEP_LADDER = [
    TowerStatus.ACTIVE_FULL,
    TowerStatus.ACTIVE_LOW_POWER,
    TowerStatus.MICRO_SLEEP,
    TowerStatus.DEEP_SLEEP,
]

_ACTION_FOR_TARGET = {
    TowerStatus.ACTIVE_LOW_POWER: AIAction.REDUCE_POWER,
    TowerStatus.MICRO_SLEEP: AIAction.MICRO_SLEEP,
    TowerStatus.DEEP_SLEEP: AIAction.DEEP_SLEEP,
}


@dataclass(frozen=True)
class Decision:
    action: AIAction
    target_status: TowerStatus
    confidence_score: float
    predicted_load_pct: float
    reason: str


class AIDecisionEngine:
    """Deterministic, explainable control policy that decides each base
    station's next power state from its current traffic utilization.

    This is a rule-based ("teacher") policy, not a trained model: it encodes
    the same hysteresis + progressive-sleep logic that a supervised
    classifier (docs/ARCHITECTURE.md §7, SleepDecisionClassifier) would
    learn to approximate from data this engine can itself generate. Every
    decision exposed here follows the same `decide(base_station,
    utilization_pct) -> Decision` contract a scikit-learn-backed engine
    would implement, so replacing this class in NetworkSimulator is a
    one-line swap, not a redesign.

    `predicted_load_pct` uses a naive/persistence forecast (next-step load
    assumed equal to the current observed load) — the standard baseline
    forecast against which any trained TrafficForecaster must prove it adds
    value.

    Design choices worth calling out:

    * Hysteresis — sleeping and waking use *different* thresholds
      (sleep_threshold < wake_threshold) instead of one shared cutoff.
      Without that gap, a station whose utilization hovers right at a single
      threshold would flip state every step ("flapping"), and every flip
      carries its own signalling and re-synchronisation cost. The dead zone
      between the two thresholds absorbs that noise.
    * Asymmetric speed — sleeping requires several *consecutive* low-traffic
      steps (a real trend), but waking fires on the very next step once
      utilization clears the wake threshold. Under-provisioning (dropped
      users) is treated as more costly than a few minutes of avoidable
      energy use, so the policy is deliberately slow to sleep and fast to
      wake.
    """

    MODEL_NAME = "rule_based_hysteresis_policy"
    MODEL_VERSION = "1.0.0"

    def __init__(self, config: SimulationConfig):
        self.config = config

    def decide(self, base_station: BaseStation, utilization_pct: float) -> Decision:
        cfg = self.config

        if utilization_pct >= cfg.overload_utilization_threshold_pct:
            # Recommends redistributing load to a neighbour; does not change
            # this station's own power state. NetworkSimulator logs the
            # recommendation but does not yet implement cross-station
            # rerouting of demand — see docs/SIMULATION_ENGINE.md, "Known
            # limitations".
            return self._build_decision(
                AIAction.OFFLOAD_TRAFFIC,
                TowerStatus.ACTIVE_FULL,
                utilization_pct,
                cfg.overload_utilization_threshold_pct,
                "Utilization at/above the overload threshold; recommend offloading "
                "traffic to a neighbouring cell.",
            )

        if utilization_pct >= cfg.wake_utilization_threshold_pct:
            if base_station.status != TowerStatus.ACTIVE_FULL:
                return self._build_decision(
                    AIAction.WAKE_UP,
                    TowerStatus.ACTIVE_FULL,
                    utilization_pct,
                    cfg.wake_utilization_threshold_pct,
                    "Utilization rose above the wake threshold; returning to full power.",
                )
            return self._build_decision(
                AIAction.STAY_ACTIVE,
                TowerStatus.ACTIVE_FULL,
                utilization_pct,
                cfg.wake_utilization_threshold_pct,
                "Utilization above the wake threshold; remaining fully active.",
            )

        if utilization_pct < cfg.sleep_utilization_threshold_pct:
            if base_station.consecutive_low_load_steps >= cfg.consecutive_steps_to_deepen_sleep:
                target = self._deepen(base_station.status)
                action = _ACTION_FOR_TARGET.get(target, AIAction.STAY_ACTIVE)
                return self._build_decision(
                    action,
                    target,
                    utilization_pct,
                    cfg.sleep_utilization_threshold_pct,
                    f"Utilization below the sleep threshold for "
                    f"{base_station.consecutive_low_load_steps} consecutive steps; "
                    f"deepening sleep to '{target.value}'.",
                )
            return self._build_decision(
                AIAction.STAY_ACTIVE,
                base_station.status,
                utilization_pct,
                cfg.sleep_utilization_threshold_pct,
                "Utilization below the sleep threshold, but not yet for enough "
                "consecutive steps to act — avoids reacting to a single low-traffic blip.",
            )

        # Between the two thresholds: the hysteresis dead zone. Hold state.
        midpoint = (cfg.sleep_utilization_threshold_pct + cfg.wake_utilization_threshold_pct) / 2
        return self._build_decision(
            AIAction.STAY_ACTIVE,
            base_station.status,
            utilization_pct,
            midpoint,
            "Utilization inside the hysteresis band; holding current state to avoid flapping.",
        )

    def _deepen(self, current: TowerStatus) -> TowerStatus:
        idx = _SLEEP_LADDER.index(current) if current in _SLEEP_LADDER else len(_SLEEP_LADDER) - 1
        return _SLEEP_LADDER[min(idx + 1, len(_SLEEP_LADDER) - 1)]

    def _build_decision(
        self,
        action: AIAction,
        target_status: TowerStatus,
        utilization_pct: float,
        threshold_pct: float,
        reason: str,
    ) -> Decision:
        """Confidence is how far the observed utilization sits from the
        threshold that drove this decision, normalised by that threshold's
        own scale and clamped to [0, 1]:

            confidence = min(1, |utilization - threshold| / threshold)

        A reading exactly on the threshold is the least certain case
        (confidence -> 0, a coin-flip on which side of the rule it falls);
        a reading far from it is the most certain (confidence -> 1). This is
        a simple, fully-explainable stand-in for the posterior class
        probability a trained classifier would report in its place.
        """
        denom = max(threshold_pct, 1e-6)
        confidence = min(1.0, abs(utilization_pct - threshold_pct) / denom)
        return Decision(
            action=action,
            target_status=target_status,
            confidence_score=round(confidence, 4),
            predicted_load_pct=round(utilization_pct, 2),
            reason=reason,
        )
