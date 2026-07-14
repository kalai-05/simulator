from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from app.simulation.carbon_emission_calculator import CarbonEmissionCalculator
from app.simulation.config import SimulationConfig
from app.simulation.emission_factors import Country
from app.simulation.energy_calculation_engine import EnergyCalculationEngine
from app.simulation.network_simulator import NetworkSimulator
from app.simulation.records import AIDecisionRecord, CarbonRecord, EnergyRecord, TrafficRecord


@dataclass
class SimulationResults:
    """The full accumulated output of one SimulationLoop.run() call, plus
    the derived headline KPIs the ARCHITECTURE.md `simulation_results` table
    is meant to hold (total_energy_kwh, total_co2_kg, avg_prb_utilization_pct).
    """

    traffic: list[TrafficRecord] = field(default_factory=list)
    energy: list[EnergyRecord] = field(default_factory=list)
    carbon: list[CarbonRecord] = field(default_factory=list)
    ai_decisions: list[AIDecisionRecord] = field(default_factory=list)

    @property
    def total_energy_kwh(self) -> float:
        # Delegates to EnergyCalculationEngine.total_energy_kwh so the
        # "sum energy across records" formula has exactly one definition.
        return EnergyCalculationEngine.total_energy_kwh(self.energy)

    @property
    def total_co2_kg(self) -> float:
        # Delegates to CarbonEmissionCalculator.total_co2_kg so "sum CO2
        # across records" has exactly one definition, same as total_energy_kwh.
        return CarbonEmissionCalculator.total_co2_kg(self.carbon)

    @property
    def avg_prb_utilization_pct(self) -> float:
        if not self.traffic:
            return 0.0
        return sum(r.prb_utilization_pct for r in self.traffic) / len(self.traffic)


class SimulationLoop:
    """Drives a NetworkSimulator through `horizon_hours` at `step_minutes`
    resolution, one step at a time, accumulating results.

    Number of steps = horizon_hours * 60 / step_minutes — e.g. 24h at a
    15-minute step is 96 steps: a full diurnal cycle at a resolution fine
    enough to resolve the traffic curve without generating an unmanageable
    volume of rows (96 steps x 100 stations = 9,600 rows per record type
    for a one-day run).
    """

    def __init__(
        self,
        config: SimulationConfig,
        ai_enabled: bool,
        country: Country = Country.UNITED_KINGDOM,
        start_time: datetime | None = None,
    ):
        self.config = config
        self.ai_enabled = ai_enabled
        self.country = country
        self.start_time = start_time or datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        self.network = NetworkSimulator(config, country=country)
        self.results = SimulationResults()

    @property
    def total_steps(self) -> int:
        return int(self.config.horizon_hours * 60 / self.config.step_minutes)

    def run(self, on_progress: Callable[[int, int], None] | None = None) -> SimulationResults:
        for step in range(self.total_steps):
            timestamp = self.start_time + timedelta(minutes=step * self.config.step_minutes)
            traffic, energy, carbon, ai_decisions = self.network.run_step(
                step, timestamp, self.ai_enabled
            )
            self.results.traffic.extend(traffic)
            self.results.energy.extend(energy)
            self.results.carbon.extend(carbon)
            self.results.ai_decisions.extend(ai_decisions)

            if on_progress is not None:
                on_progress(step + 1, self.total_steps)

        return self.results
