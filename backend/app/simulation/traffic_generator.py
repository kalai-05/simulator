from __future__ import annotations

import math
import random

from app.simulation.base_station import BaseStation
from app.simulation.config import SimulationConfig


def _poisson(lam: float, rng: random.Random) -> int:
    """Samples from a Poisson(lambda) distribution.

    For lambda < 400, uses Knuth's algorithm (Knuth, *The Art of Computer
    Programming*, Vol. 2, §3.4.1.F): a Poisson process of rate lambda has
    independent Exponential(lambda) inter-arrival times, and the number of
    arrivals in a unit interval is distributed as Poisson(lambda). Drawing
    Uniform(0,1) values and repeatedly multiplying them together is
    mathematically equivalent to summing those exponential inter-arrival
    times without ever materialising them explicitly: the loop below counts
    how many uniform draws it takes for the running product to first fall
    below e^-lambda, which is exactly that arrival count.

    For lambda >= 400, the loop above would need hundreds of iterations per
    call; instead this uses the Gaussian approximation of the Poisson
    distribution (Poisson(lambda) -> Normal(lambda, lambda) as
    lambda -> infinity, by the Central Limit Theorem), which is accurate to
    within a fraction of a percent at this scale and O(1) instead of O(lambda).
    """
    if lam <= 0:
        return 0
    if lam >= 400:
        return max(0, round(rng.gauss(lam, math.sqrt(lam))))

    threshold = math.exp(-lam)
    k = 0
    p = 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= threshold:
            return k - 1


class TrafficGenerator:
    """Produces per-step, per-station traffic demand: a diurnal load curve
    with random noise, a Poisson-distributed active-user count drawn from
    that load, and the resulting PRB (resource block) utilization.
    """

    def __init__(self, config: SimulationConfig, seed: int | None = None):
        self.config = config
        self._rng = random.Random(seed if seed is not None else config.random_seed)

    def diurnal_load_fraction(self, hour_of_day: float) -> float:
        """Smooth daily traffic curve using a raised cosine centred on the
        configured peak hour:

            L(t) = L_base + L_amplitude * (1 + cos(2*pi*(t - phi)/24)) / 2

        The raised-cosine term (1 + cos(x))/2 is bounded in [0, 1] and peaks
        exactly at t = phi (hour of day), giving a single smooth daily
        maximum and minimum with no discontinuities — a standard, simple
        stand-in for a measured diurnal traffic profile (which follows the
        same single-peak, roughly-sinusoidal shape through a 24h cycle)
        when no real traffic trace is being fitted.

        Returns a percentage in [L_base, L_base + L_amplitude].
        """
        cfg = self.config
        phase = 2 * math.pi * (hour_of_day - cfg.diurnal_peak_hour) / 24.0
        raised_cosine = (1 + math.cos(phase)) / 2.0
        return cfg.diurnal_base_load_pct + cfg.diurnal_peak_amplitude_pct * raised_cosine

    def _noisy_load_fraction(self, hour_of_day: float) -> float:
        base = self.diurnal_load_fraction(hour_of_day)
        noise = self._rng.gauss(0.0, self.config.traffic_noise_std_pct)
        return min(100.0, max(0.0, base + noise))

    def generate_active_users(
        self, base_station: BaseStation, hour_of_day: float
    ) -> tuple[int, float]:
        """Returns (active_users, load_fraction_pct) for one station at one
        instant.

        The population of *registered* users within a station's coverage
        disc is modelled as a spatial Poisson process of intensity
        `user_density_per_km2` (users per km^2) — the standard assumption in
        cellular teletraffic theory (it underlies the Erlang B/C formulas)
        because users arrive/depart the area independently of one another.
        Its expected count over the coverage disc is:

            N_registered = user_density_per_km2 * coverage_area_km2

        Only a time-varying fraction of registered users are actively
        transmitting/receiving at any instant; that fraction is the diurnal
        load curve above. The expected number of *simultaneously active*
        users is therefore:

            lambda_active = N_registered * (load_fraction_pct / 100)

        and the actual count for this step is drawn from
        Poisson(lambda_active), capturing natural random variation around
        that mean rather than a deterministic average.
        """
        load_fraction_pct = self._noisy_load_fraction(hour_of_day)
        expected_registered = self.config.user_density_per_km2 * base_station.coverage_area_km2
        lambda_active = expected_registered * (load_fraction_pct / 100.0)
        active_users = _poisson(lambda_active, self._rng)
        return active_users, load_fraction_pct

    def compute_prb_utilization(
        self, base_station: BaseStation, active_users: int
    ) -> tuple[float, float]:
        """Approximates PRB (Physical Resource Block) utilization as the
        ratio of aggregate demanded throughput to the station's serving
        capacity:

            cell_capacity_mbps = coverage_area_km2 * capacity_density_mbps_per_km2
            demanded_mbps      = active_users * avg_demand_per_user_mbps
            utilization_pct    = min(100, demanded_mbps / cell_capacity_mbps * 100)

        Capacity scales with coverage area (rather than being one flat
        constant) precisely because active_users itself scales with
        coverage area (generate_active_users draws from
        user_density_per_km2 * coverage_area_km2) — so a pico or femto
        cell, which covers a much smaller area and therefore serves far
        fewer registered users, is compared against a proportionally
        smaller capacity ceiling instead of a macro-sized one it could
        never plausibly fill.

        A real scheduler allocates a discrete grid of PRBs per millisecond
        transmission interval; this ratio is the standard continuous
        relaxation used at network-planning granularity (minutes, not
        milliseconds) — the timescale this simulator operates at.

        Returns (utilization_pct, demanded_throughput_mbps).
        """
        cfg = self.config
        cell_capacity_mbps = base_station.coverage_area_km2 * cfg.capacity_density_mbps_per_km2
        demanded_mbps = active_users * cfg.avg_demand_per_user_mbps
        utilization_pct = min(100.0, (demanded_mbps / cell_capacity_mbps) * 100.0)
        return utilization_pct, demanded_mbps

    def generate_user_positions(
        self, base_station: BaseStation, n_users: int
    ) -> list[tuple[float, float]]:
        """Places n_users uniformly at random *by area* within the
        station's coverage disc (km, absolute coordinates).

        Naively sampling r = R*U and theta = 2*pi*U (U ~ Uniform(0,1)) is
        WRONG for a uniform spatial density — it oversamples the centre,
        because area grows with r^2 while that r would be sampled linearly.
        For points uniform in area, the radial CDF must satisfy
        F(r) = r^2 / R^2 (the fraction of the disc's area within radius r).
        Inverting that CDF for sampling gives:

            r     = R * sqrt(U1)
            theta = 2 * pi * U2

        with U1, U2 ~ Uniform(0, 1) drawn independently — the sqrt is what
        corrects for the area-vs-radius relationship.
        """
        positions: list[tuple[float, float]] = []
        r_max = base_station.coverage_radius_km
        for _ in range(n_users):
            u1 = self._rng.random()
            u2 = self._rng.random()
            r = r_max * math.sqrt(u1)
            theta = 2 * math.pi * u2
            x = base_station.x_km + r * math.cos(theta)
            y = base_station.y_km + r * math.sin(theta)
            positions.append((x, y))
        return positions
