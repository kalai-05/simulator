# Telecom Simulation Engine — Design & Formula Reference

**Package:** `backend/app/simulation/` (pure Python, zero third-party dependencies — `math`, `random`, `dataclasses`, `enum`, `uuid`, `datetime`, `csv`, `json` only)
**Demo:** `backend/scripts/run_demo_simulation.py` (`python3 scripts/run_demo_simulation.py` from `backend/`, no `pip install` required)

This engine simulates a 100-station 6G radio access network over a configurable time horizon, comparing an **always-on Baseline** against an **AI-Optimized** run that puts idle base stations to sleep. Every default parameter lives in one place — `SimulationConfig` — and every formula below names the exact field it reads.

---

## 1. Architecture (OOP responsibilities)

| Class | Responsibility | Mutates state? |
|---|---|---|
| `BaseStation` | Identity, radio parameters, current power state, hysteresis counter | Yes — its own state only |
| `TrafficGenerator` | Diurnal traffic curve, Poisson user sampling, PRB utilization, user positions | No (owns only its own RNG) |
| `AIDecisionEngine` | Decides the next power state from current utilization + station state | No — pure function of its inputs |
| `EnergyCalculationEngine` | Tower/Idle/Sleep Power → Watts; Total/Saved Energy → kWh | No |
| `CarbonEmissionCalculator` | Energy + country + time of day → gCO2; multi-country reports | No |
| `NetworkSimulator` | Builds the 100-station topology; runs one time step end-to-end | Yes — orchestrates the above |
| `SimulationLoop` | Drives `NetworkSimulator` across the full horizon; accumulates results | Yes — owns the results buffer |
| `ResultsExporter` | Serialises accumulated results to CSV/JSON | No |

This is a deliberate separation: **entities** (`BaseStation`) own only their own state; **policies** (`AIDecisionEngine`) are pure decision functions with no side effects; **physics** (`TrafficGenerator`, `EnergyCalculationEngine`, `CarbonEmissionCalculator`) convert between physical quantities; **orchestration** (`NetworkSimulator`, `SimulationLoop`) sequences everything; **I/O** (`ResultsExporter`) is isolated at the edge. The whole package has no FastAPI/SQLAlchemy import, so it is independently unit-testable and runnable with a bare `python3` interpreter — the DB/API integration is a separate concern (see §7).

---

## 2. Coverage radius — link-budget derivation

`base_station.py :: estimate_coverage_radius_m`

Cellular coverage is planned with the **log-distance path loss model** (Rappaport, *Wireless Communications: Principles and Practice*):

```
PL(d) [dB] = PL(d0) + 10·n·log10(d / d0)
```

- `n` — path loss exponent: how fast signal decays with distance in this environment (`path_loss_exponent`, default 3.5 — dense urban).
- `PL(d0)` — loss already incurred at a short reference distance `d0` (`reference_path_loss_db`, `reference_distance_m`).

A link stays usable out to the distance where path loss consumes the entire **link budget** — transmit power minus the receiver's sensitivity floor, minus a fade margin that reserves headroom for random shadowing (buildings, terrain):

```
FadeMargin [dB] = z · σ_shadow                  (edge_coverage_z_score · shadow_fading_std_db)
MAPL [dB]        = TxPower − RxSensitivity − FadeMargin
d                = d0 · 10 ^ ((MAPL − PL(d0)) / (10·n))
```

`z = 1.28` targets ~90% of locations at the computed radius still receiving a usable signal — a probabilistic coverage guarantee rather than a naive "perfectly flat disc" assumption.

Transmit power (and therefore radius) varies by `StationType` — macro cells radiate the most and cover the widest area; femtocells the least:

| Type | Tx power (dBm) | ≈ Watts | ≈ Coverage radius |
|---|---|---|---|
| Macro | 46 | 39.8 W | ~545 m |
| Micro | 38 | 6.3 W | ~190 m |
| Pico | 30 | 1.0 W | ~66 m |
| Femto | 20 | 0.1 W | ~14 m |

(dBm → Watts: `P[W] = 10^((dBm − 30)/10)`, the inverse of `dBm = 10·log10(P[mW])`.)

---

## 3. User distribution — spatial Poisson process

`traffic_generator.py :: generate_active_users`, `generate_user_positions`

Registered users within a station's coverage disc are modelled as a **spatial Poisson process** of intensity `user_density_per_km2` — the standard teletraffic assumption (it underlies the classical Erlang B/C formulas) because users arrive and leave a coverage area independently of one another:

```
N_registered = user_density_per_km2 · coverage_area_km2        (A = π·r²)
```

Only a time-varying fraction of registered users are simultaneously active — that fraction is the diurnal load curve (§4). The expected number of *active* users is:

```
λ_active = N_registered · (load_fraction_pct / 100)
```

and the step's actual count is drawn from **Poisson(λ_active)**, so successive steps show natural random variation around that mean rather than a deterministic average.

**Poisson sampling** (`_poisson`) uses **Knuth's algorithm** for λ < 400: a Poisson process has independent Exponential(λ) inter-arrival times, and multiplying successive `Uniform(0,1)` draws together is mathematically equivalent to summing those inter-arrival times without generating them explicitly — the loop counts how many draws it takes for the running product to fall below `e^-λ`. For λ ≥ 400 (dense macro cells at peak), it switches to the **Gaussian approximation** `Poisson(λ) ≈ Normal(λ, λ)` (Central Limit Theorem), which is accurate to a fraction of a percent and O(1) instead of O(λ).

**Spatial placement** (`generate_user_positions`) samples uniformly *by area* inside the coverage disc. The naive `r = R·U, θ = 2π·U` over-samples the centre — area grows with `r²`, so a uniform-density radial CDF must satisfy `F(r) = r²/R²`. Inverting that CDF gives the correct sampler:

```
r     = R · sqrt(U1)
θ     = 2π · U2                    (U1, U2 ~ Uniform(0,1), independent)
```

---

## 4. Traffic load — diurnal curve and PRB utilization

`traffic_generator.py :: diurnal_load_fraction`, `compute_prb_utilization`

**Diurnal curve** — a raised cosine centred on the configured peak hour φ:

```
L(t) = L_base + L_amplitude · (1 + cos(2π(t − φ)/24)) / 2
```

`(1 + cos(x))/2` is bounded in `[0, 1]` and peaks exactly at `t = φ`, giving one smooth daily maximum/minimum with no discontinuities — a simple, explainable stand-in for a measured traffic trace, which follows the same single-peak shape. Gaussian noise `N(0, σ)` (`traffic_noise_std_pct`) is added and the result clipped to `[0, 100]`.

Defaults: `L_base = 5%` (deep-night floor, ~03:00), `L_amplitude = 65%` → peak load `70%` at 18:00.

**PRB (Physical Resource Block) utilization** approximates the ratio of demanded throughput to serving capacity:

```
cell_capacity_mbps  = coverage_area_km2 · capacity_density_mbps_per_km2
demanded_mbps       = active_users · avg_demand_per_user_mbps
utilization_pct     = min(100, demanded_mbps / cell_capacity_mbps · 100)
```

Capacity is provisioned **per km² of coverage** rather than as one flat ceiling, because `active_users` itself scales with coverage area (§3). This is the key calibration fix found during testing (§8): with a flat capacity constant, small cells — which cover a tiny area and therefore have far fewer registered users — could never plausibly saturate, while macro cells dominated all utilization-driven behaviour. Scaling capacity with area cancels that dependency out: `capacity_density_mbps_per_km2 = 75.0` is set equal to `user_density_per_km2 · avg_demand_per_user_mbps`, so in expectation **`utilization_pct ≈ load_fraction_pct`** regardless of station type — the sleep/wake thresholds below can be read directly as "percentage of registered users active," independent of cell size.

A real scheduler allocates a discrete PRB grid per millisecond transmission interval; this ratio is the standard continuous relaxation used at network-planning granularity (minutes), the timescale this simulator runs at.

---

## 5. Tower status, sleep mode, wake-up — the AI decision policy

`ai_decision_engine.py :: AIDecisionEngine.decide`

**States** (`TowerStatus`, mirroring the backend's `power_state` DB enum): `active_full → active_low_power → micro_sleep → deep_sleep`, plus `off` (administrative only — never entered automatically).

The policy is a **deterministic, explainable rule-based controller** — a "teacher policy" a trained scikit-learn classifier (ARCHITECTURE.md §7) could later approximate, behind the identical `decide(base_station, utilization_pct) -> Decision` contract.

**Hysteresis.** Sleeping and waking use *different* thresholds (`sleep_utilization_threshold_pct = 10`, `wake_utilization_threshold_pct = 25`) instead of one shared cutoff. Without that gap, a station hovering right at a single threshold would flip state every step ("flapping"), and every flip carries its own signalling/re-synchronisation cost. The dead zone between the two thresholds holds the current state.

**Progressive, confirmed sleep.** A station only deepens sleep by **one rung at a time**, and only after `consecutive_steps_to_deepen_sleep` (default 2, i.e. 30 minutes at a 15-minute step) *consecutive* steps below the sleep threshold — confirmed via `BaseStation.record_utilization`, called once per step before a decision is requested. This avoids reacting to a single low-traffic blip, and avoids an abrupt coverage hole if traffic rebounds before the next decision. The streak resets to zero whenever the station's state actually changes (`BaseStation.transition_to`), so each rung must independently earn its own confirmation window before deepening further.

**Asymmetric speed.** Waking is immediate — the very next step utilization clears the wake threshold, regardless of how long the station has been asleep. Under-provisioning (a burst of demand hitting a sleeping cell) is judged more costly than a few extra minutes of energy use, so the policy is deliberately slow to sleep and fast to wake.

**Overload.** At/above `overload_utilization_threshold_pct` (95%), the engine recommends `OFFLOAD_TRAFFIC` rather than changing this station's own power state — a signal that demand should be redirected to a neighbouring cell. *Known limitation:* the decision is logged, but `NetworkSimulator` does not yet implement cross-station load redistribution in response to it (see §8).

**Confidence score.** How far the observed utilization sits from the threshold that drove the decision, normalised by that threshold and clamped to `[0, 1]`:

```
confidence = min(1, |utilization − threshold| / threshold)
```

A reading exactly on the threshold is the least certain (confidence → 0); far from it is the most certain (confidence → 1) — a simple, fully-explainable stand-in for the posterior class probability a trained classifier would report.

**Predicted load.** Uses a **naive/persistence forecast** (next-step load assumed equal to the current observed load) — the standard baseline any trained multi-step forecaster must beat.

---

## 6. Energy Calculation Engine — Tower/Idle/Sleep Power, Total/Saved Energy

`energy_calculation_engine.py`

`EnergyCalculationEngine` computes every energy-related quantity the platform needs. Formulas that depend on configured hardware parameters (Tower/Idle/Sleep Power, per-step energy integration) are instance methods bound to a `SimulationConfig`; the aggregation/comparison formulas (Total Energy, Power Saved, Energy Saved) are pure arithmetic and exposed as `@staticmethod`s that need no configuration at all.

### 6.1 Tower Power

Power model from the EARTH project (Auer, G. et al., 2011, *"How Much Energy is Needed to Run a Wireless Network?"*, IEEE Wireless Communications 18(5)) — the standard reference model in green-networking research:

```
P_tower(load_fraction) = P0 + Δp · P_out(load_fraction)
P_out(load_fraction)   = load_fraction · P_max
```

- `P0` (`static_power_w`) — power drawn even at zero RF output: baseband processing, cooling, power-amplifier bias. Hardware that stays on regardless of traffic.
- `Δp` (`power_slope`) — marginal power cost per watt of RF power actually radiated; empirically near-linear across a real PA's operating range.
- `P_max` — the station's own `max_tx_power_w`, derived from its transmit power in §2.

In `ACTIVE_LOW_POWER`, both the static term and the RF ceiling are scaled by `low_power_cap_fraction` (k = 0.5) — fewer active carriers/antenna branches, lowering both the baseline overhead and the peak capacity available in this mode:

```
P_tower_low_power = P0·k + Δp · (load_fraction · P_max · k)
```

**Reference values** (macro station, `P_max ≈ 39.8 W`, from an actual `EnergyCalculationEngine` run):

| Load | `ACTIVE_FULL` | `ACTIVE_LOW_POWER` |
|---|---|---|
| 0% | 130.0 W | 65.0 W |
| 25% | 169.8 W | — |
| 50% | 209.6 W | 104.8 W |
| 100% | 289.2 W | 144.6 W |

### 6.2 Idle Power

The fixed cost of a station simply being powered on and ready to serve, before any traffic-driven component — exactly `P0`, i.e. Tower Power evaluated at zero load:

```
P_idle = P0 = P_tower(load_fraction = 0)
```

Kept as its own named quantity because "what does it cost just to keep this station alive" is a meaningful question on its own — it lower-bounds every active state's draw (130.0 W in the reference table above).

### 6.3 Sleep Power

A fixed, load-independent draw — unlike Tower Power, it does not depend on traffic at all, since a sleeping station serves none:

| State | Power | Rationale |
|---|---|---|
| `MICRO_SLEEP` | fixed `micro_sleep_power_w` (45 W) | RF chain off, baseband + control plane alive |
| `DEEP_SLEEP` | fixed `deep_sleep_power_w` (12 W) | Most hardware powered down, wake-up circuit alive |
| `OFF` | 0 W | Fully powered down |

### 6.4 Total Energy

Power is held constant across one simulation step (a rectangular / zero-order-hold approximation of the true, continuously-varying draw), so integrating it over that step collapses to a product:

```
E_step [kWh] = P [W] · (step_minutes / 60) / 1000
```

`/60` converts minutes → hours; `/1000` converts watts → kilowatts. Smaller steps make this rectangular approximation converge toward the true integral of a smoothly-varying power curve. **Total Energy** is then the sum of every step/station's already-integrated `energy_kwh` over whatever period is being examined:

```
E_total = Σ E_i   (for every EnergyRecord i in the period)
```

`SimulationResults.total_energy_kwh` delegates to this same static method, so there is exactly one definition of "sum energy across records" in the codebase.

### 6.5 Power Saved & Energy Saved

Given a Baseline scenario (e.g. always `ACTIVE_FULL`) and an Actual scenario (e.g. AI-Optimized) covering the same period:

```
P_saved [W]   = P_baseline − P_actual                                    (instantaneous)
E_saved [kWh] = E_baseline − E_actual                                    (time-integrated)
E_saved_pct   = (E_baseline − E_actual) / E_baseline · 100
```

`EnergyCalculationEngine.compare_energy(baseline_records, actual_records)` computes both sides' Total Energy, Energy Saved (absolute + %), and the corresponding Power Saved figures from each side's average instantaneous draw, returning one `EnergyComparisonReport`. **From an actual 100-station, 24h comparison run:**

```
Total Energy  baseline : 403.27 kWh          Avg Power  baseline : 168.0 W
Total Energy  actual   : 338.03 kWh          Avg Power  actual   : 140.8 W
Energy Saved            : 65.24 kWh (16.2%)   Power Saved          : 27.2 W (16.2%)
```

Energy Saved % and Power Saved % match here because both runs simulate the same number of station-steps (the AI-Optimized run changes *power state*, not whether a station is measured) — a useful internal-consistency check on the formulas themselves.

---

## 7. Carbon Emission Calculator — multi-country emission factors

`emission_factors.py`, `carbon_emission_calculator.py`

### 7.1 Core formula

```
Carbon = Energy Used × Emission Factor
CO2 [g] = Energy [kWh] × Emission Factor [gCO2/kWh]
```

`CarbonEmissionCalculator` is bound to one `Country` at construction time; every calculation looks up that country's grid emission factor from `COUNTRY_EMISSION_PROFILES` and applies the formula above.

### 7.2 Multi-country emission factors

Grid carbon intensity varies enormously by country — nuclear/hydro-dominated grids (Norway, Sweden, France) sit well under 100 gCO2/kWh, while coal-dominated grids (India, Poland, China) sit at 600–700+. 14 countries are registered by default, spanning that full range:

| Rank | Country | Factor (gCO2/kWh) | Grid mix |
|---|---|---|---|
| 1 | Norway | 24 | Near-100% hydro |
| 2 | Sweden | 28 | Hydro + nuclear |
| 3 | France | 56 | Nuclear + hydro |
| 4 | Brazil | 90 | Hydro dominated |
| 5 | Canada | 130 | Hydro-heavy |
| 6 | United Kingdom | 190 | Gas + growing wind/solar |
| 7 | United States | 380 | Mixed gas/coal/nuclear/renewables |
| 7 | Germany | 380 | Coal + renewables transition |
| 9 | South Korea | 430 | Coal + nuclear |
| 10 | Japan | 470 | Gas/coal heavy |
| 11 | Australia | 550 | Coal dominated |
| 12 | China | 580 | Coal dominated |
| 13 | Poland | 650 | Coal dominated |
| 14 | India | 700 | Coal dominated |

**Data provenance disclaimer** (also in `emission_factors.py`): these are illustrative, order-of-magnitude approximations for demonstration — not live, certified statistics. Real figures shift year to year with renewable build-out, nuclear fleet changes, and coal phase-outs, and depend on methodology (production- vs. consumption-based, annual average vs. real-time marginal). They are accurate enough to preserve the correct *relative ranking*, which is what the comparison reports below are for. A production deployment computing real carbon-liability figures should replace this static registry with a live data source (e.g. ElectricityMaps, Ember Climate, a national grid operator's own API).

### 7.3 Diurnal variation

Layered on top of a country's base factor as a *relative* multiplier (not a fixed absolute amount, so the same swing shape applies proportionally to any country's baseline):

```
multiplier(t) = 1 − amplitude_fraction × cos(2π(t − t_min)/24)
```

Ranges over `[1 − amplitude_fraction, 1 + amplitude_fraction]` (default ±15%) and reaches its minimum at `t_min` (default 13:00, the typical solar peak) — the same reasoning as the old single-country model, now expressed as a country-agnostic percentage swing rather than an absolute gCO2/kWh amount.

### 7.4 Reports

Two report types, both genuinely cheap to produce since Carbon = Energy × Factor is a single multiplication once the energy total is known:

- **`generate_emission_report(energy_records)`** — binds to this calculator's own country; walks a collected set of `EnergyRecord`s (e.g. one simulation run), applying the diurnal-adjusted factor per record, and returns total energy, total CO2, and the avg/min/max emission factor actually used across the period.
- **`generate_multi_country_report(total_energy_kwh)`** (`@staticmethod`) — re-scores one energy total against every supported country's *flat* base factor (no diurnal adjustment, since it has no per-record timestamps to apply one to), ranks them, and reports the lowest/highest and the ratio between them. **No re-simulation is required** — energy consumption doesn't depend on which country's grid it's measured against, so comparing 14 countries costs 14 multiplications, not 14 simulation runs.

Because the multi-country report skips the diurnal adjustment the per-step path applies, the two will differ very slightly for the same country by design — e.g. an actual run: the UK row of a multi-country report built from the AI-Optimized run's 338.03 kWh total reads 64.23 kg, while the same run's own diurnal-aware `total_co2_kg` (accumulated per-step, per-country during simulation) read 64.04 kg. Both are "correct" — they answer slightly different questions (a flat annual-average estimate vs. a diurnally-resolved one).

**Reference — multi-country report for a real AI-Optimized run (338.03 kWh total):**

```
Rank Country                Factor (gCO2/kWh)    Total CO2 (kg)
---------------------------------------------------------------
1    Norway                                24               8.1
2    Sweden                                28               9.5
3    France                                56              18.9
6    United Kingdom                       190              64.2
7    United States                        380             128.5
11   Australia                            550             185.9
14   India                                700             236.6

Lowest: NO | Highest: IN | Ratio highest/lowest: 29.2x
```

The same 338.03 kWh of energy produces a **29× difference** in carbon footprint purely from where the grid draws its power — a directly usable figure for a green-siting/colocation argument, and the reason this report exists as its own capability rather than being folded silently into the single-run summary.

`ResultsExporter.export_multi_country_report()` / `.export_emission_report()` write these as JSON (full report) and — for the multi-country case — CSV (ranked rows, for spreadsheet use).

---

## 8. Export & integration path

`results_exporter.py`

`ResultsExporter` writes one CSV per record type (`traffic_logs.csv`, `energy_logs.csv`, `carbon_logs.csv`, `ai_decisions.csv`) with column names matching the FastAPI backend's bulk-ingest DTOs (`app/schemas/*.py`) and DB columns (`database/init/schema.sql`) exactly — minus `simulation_run_id`, which belongs to a persisted run and would be attached by whatever layer POSTs these rows to `/simulations/{id}/traffic-logs` etc. A `summary.json` reports the headline KPIs (`total_energy_kwh`, `total_co2_kg`, `avg_prb_utilization_pct`) matching the `simulation_results` table shape.

**Reproducibility.** Every RNG draw in the package flows from `SimulationConfig.random_seed`. Both the Baseline and AI-Optimized demo runs use the same seed, so they see *identical* traffic demand (confirmed empirically: both report `avg_prb_utilization_pct = 37.46%` to two decimal places) — only the response to that demand differs. This isolates the energy/CO2 delta to the AI policy's effect, not to random variation between runs.

**Known limitations** (intentionally out of scope for this engine, flagged rather than silently glossed over):
- `OFFLOAD_TRAFFIC` decisions are logged but not enacted — no cross-station demand rerouting is simulated.
- The AI Decision Engine is a rule-based policy, not a trained model. It exists behind the exact interface a scikit-learn `SleepDecisionClassifier` (ARCHITECTURE.md §7) will implement, so swapping it in later is additive, not a rewrite.
- Sleeping stations still "see" the same demand a fully active station would (traffic generation is demand-driven, not capacity-throttled) — there is no simulated call-drop or QoS-violation penalty for sleeping through genuine demand. `sla_violations` tracking (present in the DB schema) is a natural extension once that penalty is modelled.

---

## 9. Calibration notes (what changed during testing, and why)

The first implementation used a flat `cell_capacity_mbps = 300` constant and a higher diurnal floor (`L_base = 15%`). Running the demo end-to-end (not just reading the code) surfaced two compounding defects:

1. **Flat capacity ceiling.** Every station type was compared against the same 300 Mbps ceiling regardless of how many users it could possibly serve — small cells (pico/femto, with an order of magnitude fewer registered users) could never approach saturation, so their utilization was permanently near zero. Fixed by deriving capacity from `coverage_area_km2 · capacity_density_mbps_per_km2`, which scales identically to how `active_users` itself scales with area.
2. **Floor above the sleep threshold.** With `L_base = 15%` sitting above `sleep_utilization_threshold_pct = 10%`, the network was asleep almost permanently (only noise excursions dipped below threshold), producing an implausible 84% "saving." Lowering `L_base` to 5% restored a defensible ~4-hour nightly low-traffic window, and reducing the sleep-confirmation window from 4 to 2 steps let stations actually reach `DEEP_SLEEP` within that window rather than stalling at intermediate rungs. The final calibration yields ~16% energy savings for the AI-Optimized run over Baseline — within the range reported in green-networking sleep-mode literature for a conservative (slow-to-sleep, fast-to-wake) hysteresis policy.

This is the honest record of what the *first* set of numbers looked like and why they were wrong, rather than presenting the final calibration as though it were correct on the first attempt.
