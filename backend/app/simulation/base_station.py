from __future__ import annotations

import math
import random
import uuid
from dataclasses import dataclass

from app.simulation.config import SimulationConfig
from app.simulation.enums import StationType, TowerStatus

# Per station-type transmit power presets, in dBm EIRP. Smaller cell types
# transmit less power by design (they exist to add capacity in a small area,
# not to cover a wide one), which is what makes their coverage radii
# (derived below) come out smaller too.
_STATION_TYPE_TX_POWER_DBM: dict[StationType, float] = {
    StationType.MACRO: 46.0,  # ~40 W
    StationType.MICRO: 38.0,  # ~6.3 W
    StationType.PICO: 30.0,  # ~1 W
    StationType.FEMTO: 20.0,  # ~0.1 W
}


def estimate_coverage_radius_m(tx_power_dbm: float, config: SimulationConfig) -> float:
    """Derives a physically-grounded cell coverage radius from a link
    budget, using the log-distance path loss model with a log-normal
    shadow-fading margin (Rappaport, *Wireless Communications: Principles
    and Practice*, Ch. 4 — the standard cellular-planning propagation model).

    Log-distance path loss:

        PL(d) [dB] = PL(d0) + 10 * n * log10(d / d0)

    n is the path loss exponent — how quickly signal strength decays with
    distance in the deployment environment (higher in dense urban clutter,
    lower in open/rural terrain) — and PL(d0) is the loss already incurred
    at a short reference distance d0.

    A link is usable at distance d only while the received signal is still
    above the receiver's sensitivity floor. The maximum range is found by
    setting the path loss equal to the largest loss the link budget can
    tolerate (the Maximum Allowable Path Loss, MAPL) and solving for d:

        MAPL [dB]  = TxPower - RxSensitivity - FadeMargin
        FadeMargin = z * sigma_shadow
        d          = d0 * 10 ^ ((MAPL - PL(d0)) / (10 * n))

    FadeMargin reserves part of the log-normal shadow-fading standard
    deviation (sigma_shadow) so that, with z=1.28, roughly 90% of locations
    at the computed radius still receive a usable signal — rather than
    assuming a perfectly flat, obstruction-free disc, which real deployments
    never are.
    """
    fade_margin_db = config.edge_coverage_z_score * config.shadow_fading_std_db
    max_allowable_path_loss_db = tx_power_dbm - config.rx_sensitivity_dbm - fade_margin_db
    exponent = (max_allowable_path_loss_db - config.reference_path_loss_db) / (
        10 * config.path_loss_exponent
    )
    return config.reference_distance_m * (10**exponent)


def _dbm_to_watts(dbm: float) -> float:
    """P[dBm] = 10*log10(P[mW]) => P[mW] = 10^(dBm/10) => P[W] = 10^((dBm-30)/10)."""
    return 10 ** ((dbm - 30) / 10)


@dataclass
class BaseStation:
    """A single simulated 6G RAN node: fixed identity/radio parameters plus
    mutable runtime state (current power state and the rolling counter used
    for sleep hysteresis).

    Deliberately a plain, DB-free dataclass — NetworkSimulator and
    ResultsExporter are the only parts of this package that know anything
    about persistence, keeping BaseStation itself trivially unit-testable.
    """

    id: uuid.UUID
    name: str
    station_type: StationType
    x_km: float
    y_km: float
    tx_power_dbm: float
    coverage_radius_m: float
    max_tx_power_w: float
    min_tx_power_w: float
    status: TowerStatus = TowerStatus.ACTIVE_FULL
    consecutive_low_load_steps: int = 0

    @classmethod
    def create(
        cls,
        name: str,
        station_type: StationType,
        x_km: float,
        y_km: float,
        config: SimulationConfig,
        rng: random.Random,
    ) -> "BaseStation":
        # +/-1 dB jitter: real deployments of the "same" station type still
        # vary a little (antenna gain, feeder loss, terrain), so 100
        # identical macro cells would be an unrealistic simplification.
        tx_power_dbm = _STATION_TYPE_TX_POWER_DBM[station_type] + rng.uniform(-1.0, 1.0)
        coverage_radius_m = estimate_coverage_radius_m(tx_power_dbm, config)
        max_tx_power_w = _dbm_to_watts(tx_power_dbm)
        return cls(
            id=uuid.uuid4(),
            name=name,
            station_type=station_type,
            x_km=x_km,
            y_km=y_km,
            tx_power_dbm=tx_power_dbm,
            coverage_radius_m=coverage_radius_m,
            max_tx_power_w=max_tx_power_w,
            # 5% of max: the floor below which the link is considered too
            # unreliable to be worth keeping the RF chain on for.
            min_tx_power_w=max_tx_power_w * 0.05,
        )

    @property
    def coverage_radius_km(self) -> float:
        return self.coverage_radius_m / 1000.0

    @property
    def coverage_area_km2(self) -> float:
        """A = pi * r^2 — area of the circular coverage disc."""
        return math.pi * self.coverage_radius_km**2

    @property
    def is_serving(self) -> bool:
        return self.status != TowerStatus.OFF

    def distance_km_to(self, other: "BaseStation") -> float:
        """Straight-line (Euclidean) distance between two stations' sites."""
        return math.hypot(self.x_km - other.x_km, self.y_km - other.y_km)

    def record_utilization(self, utilization_pct: float, sleep_threshold_pct: float) -> None:
        """Updates the consecutive-low-load streak the AI decision engine
        uses for sleep hysteresis. Called once per step, before a decision
        is requested, so `decide()` itself can stay a pure function of the
        station's current state.
        """
        if utilization_pct < sleep_threshold_pct:
            self.consecutive_low_load_steps += 1
        else:
            self.consecutive_low_load_steps = 0

    def transition_to(self, new_status: TowerStatus) -> None:
        """Applies a power-state change and resets the hysteresis streak
        whenever the state actually changes — each rung starts counting its
        own consecutive-low-load streak from zero, rather than inheriting
        the streak that triggered the previous transition.
        """
        if new_status != self.status:
            self.consecutive_low_load_steps = 0
        self.status = new_status
