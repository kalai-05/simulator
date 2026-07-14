from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from app.simulation.base_station import BaseStation
from app.simulation.config import SimulationConfig
from app.simulation.enums import TowerStatus
from app.simulation.records import EnergyRecord


@dataclass(frozen=True)
class EnergyComparisonReport:
    """Output of EnergyCalculationEngine.compare_energy — a Baseline vs.
    Actual (e.g. AI-Optimized) energy comparison over a matched period."""

    baseline_total_energy_kwh: float
    actual_total_energy_kwh: float
    energy_saved_kwh: float
    energy_saved_pct: float
    baseline_avg_power_watts: float
    actual_avg_power_watts: float
    power_saved_watts: float
    power_saved_pct: float


class EnergyCalculationEngine:
    """Calculates every energy-related quantity the platform needs: the
    instantaneous power a station draws (broken down into Tower Power,
    Idle Power, and Sleep Power), the energy that power integrates to over
    time (Total Energy), and how much power/energy a policy saves relative
    to a baseline (Power Saved, Energy Saved).

    Power model — the EARTH project's linear base station power model
    (Auer, G. et al., 2011, "How Much Energy is Needed to Run a Wireless
    Network?", IEEE Wireless Communications, 18(5)), the standard reference
    model in green-networking research:

        P_active(load_fraction) = P0 + delta_p * P_out(load_fraction)
        P_out(load_fraction)    = load_fraction * P_max

    P0 is the static power drawn even at zero RF output (signal processing,
    cooling, power-amplifier bias — hardware that stays on regardless of
    traffic); delta_p is the marginal power cost per watt of RF power
    actually radiated; P_out scales linearly with traffic load up to the
    station's maximum transmit power P_max. This linear relationship is an
    empirically-validated approximation of real base station power
    amplifiers across their operating range.

    The formula methods that depend on configured hardware parameters
    (Tower/Idle/Sleep Power, and per-step energy integration) are instance
    methods bound to a SimulationConfig; the aggregation/comparison methods
    (Total Energy, Power Saved, Energy Saved) are pure arithmetic that needs
    no configuration, so they are exposed as static methods usable without
    constructing an engine at all.
    """

    def __init__(self, config: SimulationConfig):
        self.config = config

    # --- Tower / Idle / Sleep Power -----------------------------------------

    def tower_power_watts(
        self, max_tx_power_w: float, load_fraction_pct: float, low_power_mode: bool = False
    ) -> float:
        """Tower Power — the power a station draws while actively serving
        traffic (ACTIVE_FULL, or ACTIVE_LOW_POWER with a reduced ceiling):

            load_fraction = clip(load_fraction_pct / 100, 0, 1)
            P_out         = load_fraction * P_max
            P_tower       = P0 + delta_p * P_out

        In ACTIVE_LOW_POWER, both the static term and the RF ceiling P_max
        are scaled down by `low_power_cap_fraction` — representing fewer
        active carriers/antenna branches, which lowers both the baseline
        overhead AND the peak capacity available in this mode:

            P_tower_low_power = (P0 * cap) + delta_p * (load_fraction * P_max * cap)
        """
        cfg = self.config
        load_fraction = min(1.0, max(0.0, load_fraction_pct / 100.0))

        if low_power_mode:
            capped_max_w = max_tx_power_w * cfg.low_power_cap_fraction
            p_out = load_fraction * capped_max_w
            return (cfg.static_power_w * cfg.low_power_cap_fraction) + cfg.power_slope * p_out

        p_out = load_fraction * max_tx_power_w
        return cfg.static_power_w + cfg.power_slope * p_out

    def idle_power_watts(self) -> float:
        """Idle Power — the fixed cost of a station simply being powered on
        and ready to serve, before any traffic-driven component: exactly P0,
        i.e. tower_power_watts(...) evaluated at zero load
        (P_idle = P0 = tower_power_watts(load_fraction_pct=0)). Kept as its
        own named method because "what does it cost just to keep this
        station alive" is a meaningful, frequently-asked question on its own
        — e.g. it lower-bounds any ACTIVE state's draw.
        """
        return self.config.static_power_w

    def sleep_power_watts(self, status: TowerStatus) -> float:
        """Sleep Power — the fixed, load-independent draw of an
        energy-saving sleep state (unlike Tower Power, it does not depend on
        traffic at all, since a sleeping station serves none):

            MICRO_SLEEP — RF chain off, baseband + control plane alive
            DEEP_SLEEP  — most hardware powered down, wake-up circuit alive
        """
        if status == TowerStatus.MICRO_SLEEP:
            return self.config.micro_sleep_power_w
        if status == TowerStatus.DEEP_SLEEP:
            return self.config.deep_sleep_power_w
        raise ValueError(
            f"{status} is not a sleep state — use tower_power_watts, idle_power_watts, "
            "or off_power_watts instead"
        )

    def off_power_watts(self) -> float:
        """OFF is the trivial case: fully powered down, 0 W."""
        return self.config.off_power_w

    def compute_power_watts(self, base_station: BaseStation, load_fraction_pct: float) -> float:
        """Convenience dispatcher used by NetworkSimulator: routes to
        whichever of the formulas above matches the station's current power
        state, extracting the parameters each one needs from the station.
        """
        status = base_station.status
        if status == TowerStatus.ACTIVE_FULL:
            return self.tower_power_watts(base_station.max_tx_power_w, load_fraction_pct)
        if status == TowerStatus.ACTIVE_LOW_POWER:
            return self.tower_power_watts(
                base_station.max_tx_power_w, load_fraction_pct, low_power_mode=True
            )
        if status in (TowerStatus.MICRO_SLEEP, TowerStatus.DEEP_SLEEP):
            return self.sleep_power_watts(status)
        return self.off_power_watts()  # TowerStatus.OFF

    # --- Energy (power integrated over time) --------------------------------

    def compute_energy_kwh(self, power_watts: float, step_minutes: int) -> float:
        """Energy is power integrated over time. Power is held constant
        across one simulation step (a rectangular / zero-order-hold
        approximation of the true, continuously-varying draw), so the
        integral collapses to a simple product:

            E [kWh] = P [W] * (step_minutes / 60) / 1000

        The /60 converts minutes to hours (kWh is a power-times-hours unit);
        the /1000 converts watts to kilowatts. Smaller step sizes make this
        rectangular approximation converge toward the true integral of a
        smoothly time-varying power curve.
        """
        step_hours = step_minutes / 60.0
        return (power_watts * step_hours) / 1000.0

    @staticmethod
    def total_energy_kwh(energy_records: Iterable[EnergyRecord]) -> float:
        """Total Energy — the sum of every record's already-integrated
        energy_kwh:

            E_total = sum(E_i for i in records)

        Summing across many steps and/or stations integrates the network's
        full energy consumption over whatever period the records span (one
        step, one station's whole day, or an entire fleet's run).
        """
        return sum(record.energy_kwh for record in energy_records)

    # --- Power Saved / Energy Saved -----------------------------------------

    @staticmethod
    def power_saved_watts(baseline_power_watts: float, actual_power_watts: float) -> float:
        """Power Saved — the instantaneous difference between what a
        station would draw under a baseline policy and what it actually
        draws under the policy being evaluated:

            P_saved = P_baseline - P_actual

        Positive means the actual policy draws less power than the
        baseline at that instant; negative would mean it draws more.
        """
        return baseline_power_watts - actual_power_watts

    @staticmethod
    def energy_saved_kwh(baseline_total_kwh: float, actual_total_kwh: float) -> float:
        """Energy Saved — the time-integrated counterpart of Power Saved,
        over a full run or comparison period:

            E_saved = E_baseline - E_actual
        """
        return baseline_total_kwh - actual_total_kwh

    @staticmethod
    def energy_saved_pct(baseline_total_kwh: float, actual_total_kwh: float) -> float:
        """Energy Saved as a percentage of the baseline:

            E_saved_pct = (E_baseline - E_actual) / E_baseline * 100

        Returns 0 rather than dividing by zero when the baseline itself
        consumed no energy (e.g. an empty comparison period).
        """
        if baseline_total_kwh <= 0:
            return 0.0
        return (baseline_total_kwh - actual_total_kwh) / baseline_total_kwh * 100.0

    @staticmethod
    def compare_energy(
        baseline_records: Iterable[EnergyRecord], actual_records: Iterable[EnergyRecord]
    ) -> EnergyComparisonReport:
        """Builds a full Baseline-vs-Actual comparison from two sets of
        EnergyRecords covering the same period: Total Energy for each side,
        Energy Saved (absolute and %), and the corresponding Power Saved
        figures based on each side's average instantaneous draw.
        """
        baseline_list = list(baseline_records)
        actual_list = list(actual_records)

        baseline_total = EnergyCalculationEngine.total_energy_kwh(baseline_list)
        actual_total = EnergyCalculationEngine.total_energy_kwh(actual_list)

        baseline_avg_power = (
            sum(r.power_watts for r in baseline_list) / len(baseline_list) if baseline_list else 0.0
        )
        actual_avg_power = (
            sum(r.power_watts for r in actual_list) / len(actual_list) if actual_list else 0.0
        )

        power_saved = EnergyCalculationEngine.power_saved_watts(baseline_avg_power, actual_avg_power)
        power_saved_pct = (
            (power_saved / baseline_avg_power * 100.0) if baseline_avg_power > 0 else 0.0
        )

        return EnergyComparisonReport(
            baseline_total_energy_kwh=round(baseline_total, 4),
            actual_total_energy_kwh=round(actual_total, 4),
            energy_saved_kwh=round(
                EnergyCalculationEngine.energy_saved_kwh(baseline_total, actual_total), 4
            ),
            energy_saved_pct=round(
                EnergyCalculationEngine.energy_saved_pct(baseline_total, actual_total), 2
            ),
            baseline_avg_power_watts=round(baseline_avg_power, 2),
            actual_avg_power_watts=round(actual_avg_power, 2),
            power_saved_watts=round(power_saved, 2),
            power_saved_pct=round(power_saved_pct, 2),
        )
