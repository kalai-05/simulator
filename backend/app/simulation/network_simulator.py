from __future__ import annotations

import math
import random
from datetime import datetime

from app.simulation.ai_decision_engine import AIDecisionEngine
from app.simulation.base_station import BaseStation
from app.simulation.carbon_emission_calculator import CarbonEmissionCalculator
from app.simulation.config import SimulationConfig
from app.simulation.emission_factors import Country
from app.simulation.energy_calculation_engine import EnergyCalculationEngine
from app.simulation.enums import StationType
from app.simulation.records import AIDecisionRecord, CarbonRecord, EnergyRecord, TrafficRecord
from app.simulation.traffic_generator import TrafficGenerator

# Heterogeneous-network (HetNet) composition: a macro grid providing blanket
# coverage, in-filled with progressively smaller/cheaper cell types that add
# capacity in hotspots — the standard real-world pattern, rather than 100
# identical stations.
_STATION_TYPE_WEIGHTS: list[tuple[StationType, float]] = [
    (StationType.MACRO, 0.60),
    (StationType.MICRO, 0.25),
    (StationType.PICO, 0.10),
    (StationType.FEMTO, 0.05),
]

StepOutput = tuple[
    list[TrafficRecord], list[EnergyRecord], list[CarbonRecord], list[AIDecisionRecord]
]


class NetworkSimulator:
    """Owns the fleet of BaseStation instances and drives one simulation
    step at a time: generate traffic -> (optionally) AI decision -> apply
    state transition -> compute power/energy -> compute carbon.
    """

    def __init__(self, config: SimulationConfig, country: Country = Country.UNITED_KINGDOM):
        self.config = config
        self.country = country
        self._rng = random.Random(config.random_seed)
        self.traffic_generator = TrafficGenerator(config, seed=config.random_seed)
        self.ai_decision_engine = AIDecisionEngine(config)
        self.energy_engine = EnergyCalculationEngine(config)
        self.carbon_engine = CarbonEmissionCalculator(country)
        self.base_stations: list[BaseStation] = self._build_base_stations()

    def _build_base_stations(self) -> list[BaseStation]:
        """Places stations on a roughly-square grid covering the service
        area, each perturbed by a random jitter (up to 30% of the grid
        spacing) so the topology isn't a perfectly artificial lattice —
        approximating how real macro-grid deployments are adjusted for
        available sites, while still guaranteeing even area coverage.
        """
        cfg = self.config
        grid_size = math.ceil(math.sqrt(cfg.num_base_stations))
        spacing_x = cfg.area_width_km / grid_size
        spacing_y = cfg.area_height_km / grid_size

        stations: list[BaseStation] = []
        for i in range(cfg.num_base_stations):
            row, col = divmod(i, grid_size)
            jitter_x = self._rng.uniform(-spacing_x * 0.3, spacing_x * 0.3)
            jitter_y = self._rng.uniform(-spacing_y * 0.3, spacing_y * 0.3)
            x_km = min(max(col * spacing_x + spacing_x / 2 + jitter_x, 0.0), cfg.area_width_km)
            y_km = min(max(row * spacing_y + spacing_y / 2 + jitter_y, 0.0), cfg.area_height_km)

            station = BaseStation.create(
                name=f"BS-{i + 1:03d}",
                station_type=self._weighted_station_type(),
                x_km=x_km,
                y_km=y_km,
                config=cfg,
                rng=self._rng,
            )
            stations.append(station)
        return stations

    def _weighted_station_type(self) -> StationType:
        r = self._rng.random()
        cumulative = 0.0
        for station_type, weight in _STATION_TYPE_WEIGHTS:
            cumulative += weight
            if r <= cumulative:
                return station_type
        return _STATION_TYPE_WEIGHTS[-1][0]

    def run_step(self, time_step: int, timestamp: datetime, ai_enabled: bool) -> StepOutput:
        """Runs one time step across every serving station.

        `ai_enabled=False` is the Baseline run: no AIDecisionEngine call, no
        state transition, so every station simply stays at its initial
        ACTIVE_FULL state for the whole horizon — the "always-on" network
        the AI-Optimized run is measured against.
        """
        hour_of_day = timestamp.hour + timestamp.minute / 60.0

        traffic_records: list[TrafficRecord] = []
        energy_records: list[EnergyRecord] = []
        carbon_records: list[CarbonRecord] = []
        ai_records: list[AIDecisionRecord] = []

        for station in self.base_stations:
            if not station.is_serving:
                continue  # OFF is an administrative state; not auto-managed here

            active_users, load_fraction_pct = self.traffic_generator.generate_active_users(
                station, hour_of_day
            )
            utilization_pct, throughput_mbps = self.traffic_generator.compute_prb_utilization(
                station, active_users
            )

            traffic_records.append(
                TrafficRecord(
                    base_station_id=station.id,
                    time_step=time_step,
                    recorded_at=timestamp,
                    active_users=active_users,
                    prb_utilization_pct=round(utilization_pct, 2),
                    throughput_mbps=round(throughput_mbps, 2),
                )
            )

            if ai_enabled:
                station.record_utilization(utilization_pct, self.config.sleep_utilization_threshold_pct)
                decision = self.ai_decision_engine.decide(station, utilization_pct)
                if decision.target_status != station.status:
                    station.transition_to(decision.target_status)
                ai_records.append(
                    AIDecisionRecord(
                        base_station_id=station.id,
                        time_step=time_step,
                        recorded_at=timestamp,
                        model_name=self.ai_decision_engine.MODEL_NAME,
                        model_version=self.ai_decision_engine.MODEL_VERSION,
                        recommended_action=decision.action,
                        confidence_score=decision.confidence_score,
                        predicted_load_pct=decision.predicted_load_pct,
                        reason=decision.reason,
                        applied=True,
                    )
                )

            power_watts = self.energy_engine.compute_power_watts(station, utilization_pct)
            energy_kwh = self.energy_engine.compute_energy_kwh(
                power_watts, self.config.step_minutes
            )
            energy_records.append(
                EnergyRecord(
                    base_station_id=station.id,
                    time_step=time_step,
                    recorded_at=timestamp,
                    power_watts=round(power_watts, 2),
                    energy_kwh=round(energy_kwh, 6),
                    power_state=station.status,
                )
            )

            co2_grams, intensity = self.carbon_engine.calculate_emissions(energy_kwh, hour_of_day)
            carbon_records.append(
                CarbonRecord(
                    base_station_id=station.id,
                    time_step=time_step,
                    recorded_at=timestamp,
                    grid_carbon_intensity_gco2_kwh=round(intensity, 2),
                    co2_emitted_grams=round(co2_grams, 4),
                )
            )

        return traffic_records, energy_records, carbon_records, ai_records
