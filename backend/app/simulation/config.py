from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SimulationConfig:
    """All tunable constants for the network simulation, gathered in one
    place so every formula in this package references a named, documented
    parameter instead of a magic number.

    Defaults are illustrative, physically-plausible values (see
    docs/SIMULATION_ENGINE.md for how each was chosen and the formulas that
    consume them) — not a calibration against one specific vendor's
    published figures. Recalibrating the whole engine to a real deployment
    is a matter of overriding these fields.
    """

    # --- Network topology ---
    num_base_stations: int = 100
    area_width_km: float = 20.0
    area_height_km: float = 20.0
    random_seed: int = 42

    # --- Coverage / radio propagation (log-distance path loss model) ---
    # PL(d) [dB] = PL(d0) + 10 * n * log10(d / d0)
    path_loss_exponent: float = 3.5  # n: urban macro-cell, typical range 2.7-4.0
    reference_distance_m: float = 1.0  # d0: close-in reference distance
    reference_path_loss_db: float = 40.0  # PL(d0): free-space loss at d0 (~2 GHz)
    shadow_fading_std_db: float = 8.0  # sigma of log-normal shadow fading
    edge_coverage_z_score: float = 1.28  # z for ~90% cell-edge coverage probability
    rx_sensitivity_dbm: float = -100.0  # minimum usable receiver signal level

    # --- User distribution (spatial Poisson process) ---
    user_density_per_km2: float = 300.0  # lambda: average registered users per km^2

    # --- Traffic (diurnal load model) ---
    diurnal_base_load_pct: float = 5.0  # L_base: deep-night floor (~03:00)
    diurnal_peak_amplitude_pct: float = 65.0  # L_amplitude -> peak load = 70%
    diurnal_peak_hour: float = 18.0  # phi: hour-of-day of peak traffic
    traffic_noise_std_pct: float = 4.0  # sigma of additive Gaussian noise
    avg_demand_per_user_mbps: float = 0.25  # average per-user throughput demand
    # Capacity is provisioned *per km^2 of coverage* rather than as one flat
    # ceiling, so a station's serving capacity scales with its registered
    # user population the same way a smaller cell's population does (both
    # derive from the same coverage_area_km2). Calibrated to
    # user_density_per_km2 * avg_demand_per_user_mbps so that, in
    # expectation, PRB utilization tracks the diurnal load fraction
    # directly (utilization_pct ~= load_fraction_pct) regardless of
    # station type — see TrafficGenerator.compute_prb_utilization.
    capacity_density_mbps_per_km2: float = 75.0

    # --- Power model (EARTH / Auer et al. linear power model) ---
    static_power_w: float = 130.0  # P0: baseband + cooling + PA bias at zero load
    power_slope: float = 4.0  # delta_p: incremental power per watt of RF output
    low_power_cap_fraction: float = 0.5  # RF/hardware ceiling fraction in ACTIVE_LOW_POWER
    micro_sleep_power_w: float = 45.0  # fixed draw: RF off, baseband/control alive
    deep_sleep_power_w: float = 12.0  # fixed draw: mostly powered down
    off_power_w: float = 0.0

    # --- AI / rule-based decision policy (hysteresis thresholds) ---
    sleep_utilization_threshold_pct: float = 10.0
    wake_utilization_threshold_pct: float = 25.0
    consecutive_steps_to_deepen_sleep: int = 2
    overload_utilization_threshold_pct: float = 95.0

    # Carbon intensity is no longer a SimulationConfig field: emission
    # factors are country-specific (see emission_factors.py) rather than
    # simulation-specific, so CarbonEmissionCalculator is configured with a
    # Country instead of reading these values from here.

    # --- Simulation clock ---
    step_minutes: int = 15
    horizon_hours: int = 24
