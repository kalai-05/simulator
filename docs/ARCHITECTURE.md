# AI-Native 6G Green Network Simulator for Climate Change Mitigation
### Software Architecture Document (MSc Project)

**Stack:** Angular 20 + Angular Material + Chart.js · FastAPI · PostgreSQL · Pure Python (simulation) · Scikit-learn (AI)

---

## 0. Architectural Overview & Principles

The system simulates a 6G radio access network (RAN) composed of base stations and cells, subjects it to realistic traffic load over time, and uses an **AI decision layer** to control base station power states (active / low-power / micro-sleep / deep-sleep / off) in order to minimise **energy consumption** and **CO₂ emissions** while respecting QoS constraints. Every simulation can be run twice — **Baseline** (always-on, rule-based) and **AI-Optimized** — so the platform can quantitatively demonstrate the climate impact of AI-native network control.

Guiding principles:

- **Layered / Clean Architecture** on the backend — API, Service, Domain, and Data layers are separated so the Simulation Engine and AI Engine remain framework-agnostic, pure-Python modules that are independently testable and swappable.
- **Feature-based, standalone-component Angular architecture** — no NgModules; lazy-loaded routes; signals for state.
- **Closed-loop AI control**, conceptually mirroring the O-RAN RIC split: a **Non-Real-Time loop** (offline model training on historical simulation data, minutes–hours) and a **Near-Real-Time loop** (per-time-step inference during a running simulation, milliseconds–seconds).
- **Reproducibility** — every simulation run is seeded and versioned (topology, traffic profile, AI model version) so results are scientifically defensible for the thesis.
- **Cloud-agnostic deployment** via containers, so the same artifact runs on a laptop (Docker Compose) for the viva demo or on managed Kubernetes for a hosted demo.

---

## 1. Complete Folder Structure

```
ai-native-6g-green-simulator/
├── frontend/                                # Angular 20 SPA
│   ├── src/
│   │   ├── app/
│   │   │   ├── core/                        # Singleton, app-wide concerns
│   │   │   │   ├── auth/                    # AuthService, token storage
│   │   │   │   ├── interceptors/            # JWT, error, loading interceptors
│   │   │   │   ├── guards/                  # authGuard, roleGuard
│   │   │   │   ├── services/                # ApiClient, WebSocketService, NotificationService
│   │   │   │   └── models/                  # Shared TS interfaces/DTOs
│   │   │   ├── shared/                      # Reusable, presentation-only
│   │   │   │   ├── components/              # kpi-card, status-badge, data-table
│   │   │   │   ├── charts/                  # line-chart, bar-chart, donut-chart (Chart.js wrappers)
│   │   │   │   ├── pipes/
│   │   │   │   ├── directives/
│   │   │   │   └── ui/                      # Angular Material theming, layout shell
│   │   │   ├── features/                    # Route-level, lazy-loaded feature areas
│   │   │   │   ├── auth/                    # login, register
│   │   │   │   ├── dashboard/                # global KPI overview
│   │   │   │   ├── topology-builder/        # design network topology (map/grid canvas)
│   │   │   │   ├── traffic-profiles/        # manage traffic scenarios
│   │   │   │   ├── simulation-control/      # configure & launch runs, live progress
│   │   │   │   ├── simulation-results/      # energy/carbon/traffic charts, baseline vs AI
│   │   │   │   ├── ai-lab/                  # model registry, training metrics, recommendations
│   │   │   │   └── reports/                 # exportable summary views
│   │   │   ├── layout/                      # shell: toolbar, sidenav, breadcrumbs
│   │   │   ├── app.config.ts                # providers (router, http, animations)
│   │   │   ├── app.routes.ts                # top-level lazy routes
│   │   │   └── app.ts                       # root standalone component
│   │   ├── assets/
│   │   ├── environments/                    # environment.ts / environment.prod.ts
│   │   └── styles/                          # Material theme, global SCSS tokens
│   ├── angular.json
│   ├── package.json
│   └── tsconfig*.json
│
├── backend/                                  # FastAPI application
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── routers/                 # auth, regions, topologies, base_stations,
│   │   │       │                             # cells, traffic_profiles, simulations,
│   │   │       │                             # ai_models, dashboard, alerts
│   │   │       ├── websocket/                # simulation progress channel
│   │   │       └── deps.py                   # shared FastAPI dependencies (auth, db session)
│   │   ├── core/
│   │   │   ├── config.py                     # pydantic-settings, env-driven config
│   │   │   ├── security.py                   # JWT, password hashing
│   │   │   ├── logging.py                    # structured logging setup
│   │   │   └── exceptions.py                 # domain -> HTTP exception mapping
│   │   ├── schemas/                          # Pydantic request/response DTOs (per resource)
│   │   ├── models/                           # SQLAlchemy ORM models (per table)
│   │   ├── repositories/                     # data-access classes, one per aggregate
│   │   ├── services/                         # business logic orchestration
│   │   │   ├── auth_service.py
│   │   │   ├── topology_service.py
│   │   │   ├── simulation_service.py
│   │   │   ├── ai_service.py
│   │   │   └── dashboard_service.py
│   │   ├── domain/                           # framework-free domain entities & value objects
│   │   │   ├── entities/                     # BaseStation, Cell, NetworkTopology
│   │   │   └── enums/                        # BaseStationState, RunStatus, ActionType
│   │   ├── simulation/                       # PURE PYTHON simulation engine (no FastAPI deps)
│   │   │   ├── engine/                       # time-step orchestrator, scenario runner
│   │   │   ├── entities/                     # simulated BaseStation/Cell runtime state
│   │   │   ├── traffic_generators/           # diurnal pattern + stochastic noise models
│   │   │   ├── power_models/                 # empirical power-vs-load models
│   │   │   ├── carbon_models/                # grid carbon-intensity -> CO2 conversion
│   │   │   ├── policies/                     # rule-based baseline sleep policy
│   │   │   └── state_machine/                # base-station power-state transitions
│   │   ├── ai/                               # SCIKIT-LEARN AI engine
│   │   │   ├── feature_engineering/          # feature builders from historical records
│   │   │   ├── models/                       # traffic_forecaster, sleep_classifier,
│   │   │   │                                 # bs_clusterer, anomaly_detector
│   │   │   ├── training/                     # offline training pipelines
│   │   │   ├── inference/                    # low-latency prediction service used by engine
│   │   │   ├── registry/                     # model versioning & activation logic
│   │   │   └── artifacts/                    # persisted joblib model binaries (gitignored)
│   │   ├── db/
│   │   │   ├── session.py                    # engine/session factory
│   │   │   └── base.py                       # declarative base, metadata
│   │   ├── tasks/                            # background task orchestration for long runs
│   │   └── main.py                           # FastAPI app factory, router registration
│   ├── alembic/                              # database migrations
│   ├── tests/
│   │   ├── unit/                             # simulation, AI, service unit tests
│   │   └── integration/                      # API + DB integration tests
│   ├── pyproject.toml
│   └── Dockerfile
│
├── database/
│   ├── init/                                 # initial DDL / seed scripts (regions, demo topology)
│   └── erd/                                  # exported ER diagrams
│
├── infra/                                    # deployment & operations
│   ├── docker/                               # docker-compose.yml, docker-compose.prod.yml
│   ├── nginx/                                # reverse proxy / TLS config
│   ├── k8s/                                  # namespace, deployments, services, ingress, hpa
│   └── terraform/                            # optional IaC for cloud provisioning
│
├── docs/                                     # architecture docs, ADRs, diagrams (this file)
├── .github/workflows/                        # ci.yml, cd.yml
├── .env.example
└── README.md
```

---

## 2. Backend Architecture (FastAPI)

Layered / clean architecture, dependency flows inward:

| Layer | Responsibility | Depends on |
|---|---|---|
| **API Layer** (`api/v1/routers`) | HTTP/WebSocket contracts, request validation, auth guard, versioning (`/api/v1`) | Service Layer |
| **Schema Layer** (`schemas/`) | Pydantic v2 request/response DTOs, decoupled from ORM models | — |
| **Service Layer** (`services/`) | Use-case orchestration (e.g. "start a simulation run"), transaction boundaries | Domain, Repositories, Simulation/AI engines |
| **Domain Layer** (`domain/`) | Framework-free entities & enums representing network concepts | — (pure Python) |
| **Repository Layer** (`repositories/`) | SQLAlchemy 2.0 query encapsulation, one repository per aggregate root | ORM Models, DB session |
| **Simulation Engine** (`simulation/`) | Deterministic, pure-Python discrete time-step simulator | Domain entities only |
| **AI Engine** (`ai/`) | Scikit-learn training & inference, model registry | Domain entities, persisted feature data |

Cross-cutting infrastructure (`core/`):
- **Config** — `pydantic-settings`, 12-factor environment variables (DB URL, JWT secret, CORS origins).
- **Security** — OAuth2 password flow, JWT access + refresh tokens, bcrypt password hashing, role-based guard (`admin`, `researcher`, `viewer`).
- **Dependency Injection** — FastAPI `Depends()` graph wires DB session → repositories → services → routers.
- **Exception Handling** — domain exceptions (e.g. `TopologyNotFound`) mapped centrally to HTTP status codes.
- **Async execution model** — request handlers are `async def`; the CPU-bound simulation loop and model training run inside `run_in_executor` / a `ProcessPoolExecutor` (or, at scale, an external worker) so the event loop stays responsive for concurrent API/WebSocket traffic.
- **Real-time channel** — a WebSocket router publishes per-step simulation progress (via an in-process pub/sub, or Redis pub/sub when horizontally scaled) so the frontend can animate long-running runs live.
- **Testing** — `pytest` unit tests target the Simulation Engine and AI Engine in isolation (no HTTP/DB), plus integration tests hitting the API with a test database.

---

## 3. Frontend Architecture (Angular 20)

Standalone-component, signal-based architecture — no NgModules.

| Layer | Contents | Notes |
|---|---|---|
| **core/** | `AuthService`, `ApiClient` (typed HTTP wrapper), `WebSocketService`, HTTP interceptors (JWT attach, global error → snackbar), route guards | Singleton, provided in root |
| **shared/** | Presentational components (`kpi-card`, `status-badge`, `data-table`), Chart.js wrapper components (`line-chart`, `bar-chart`, `donut-chart`, `heat-grid`), pipes (`watts`, `co2`, `kwh`), Material theming shell | No business logic, `@Input`/`@Output` only |
| **features/** | One folder per lazy-loaded route; each exposes standalone components + a **Signal Store** service (`signal()`/`computed()`/`effect()`) holding that feature's state | Code-split via `loadComponent`/`loadChildren` |
| **layout/** | App shell — Material toolbar, side navigation, breadcrumb, theme toggle | Wraps `<router-outlet>` |

Feature map:

- **auth** — login / register forms (Reactive Forms + Material).
- **dashboard** — fleet-wide KPI cards (total energy, CO₂, active base stations) and trend charts.
- **topology-builder** — visual grid/map canvas to place base stations & cells, assign region (for grid carbon intensity).
- **traffic-profiles** — CRUD for reusable diurnal traffic scenarios (urban/suburban/rural/event).
- **simulation-control** — configure a run (topology, traffic profile, AI on/off, horizon, step size), launch it, watch live progress via `WebSocketService`.
- **simulation-results** — Chart.js time-series (energy, CO₂, PRB utilization), Baseline-vs-AI-Optimized comparison views.
- **ai-lab** — model registry table (algorithm, version, metrics), trigger retraining, inspect per-run AI recommendations.
- **reports** — printable/exportable summary of a run's climate-impact KPIs.

State management: **native Angular signals** per feature (no NgRx) plus one root `SessionStore` (auth/user, theme). This keeps the store colocated with its feature, avoids boilerplate, and is idiomatic for Angular 20.

---

## 4. Database Schema (PostgreSQL)

```mermaid
erDiagram
    USERS ||--o{ NETWORK_TOPOLOGIES : creates
    REGIONS ||--o{ NETWORK_TOPOLOGIES : "located in"
    REGIONS ||--o{ GRID_CARBON_INTENSITY : has
    NETWORK_TOPOLOGIES ||--o{ BASE_STATIONS : contains
    BASE_STATIONS ||--o{ CELLS : contains
    NETWORK_TOPOLOGIES ||--o{ SIMULATION_RUNS : "simulated as"
    TRAFFIC_PROFILES ||--o{ SIMULATION_RUNS : "drives"
    SIMULATION_RUNS ||--o{ TRAFFIC_LOAD_RECORDS : produces
    SIMULATION_RUNS ||--o{ ENERGY_CONSUMPTION_RECORDS : produces
    SIMULATION_RUNS ||--o{ CARBON_EMISSION_RECORDS : produces
    SIMULATION_RUNS ||--o{ AI_RECOMMENDATIONS : produces
    SIMULATION_RUNS ||--o{ AI_PREDICTIONS : produces
    SIMULATION_RUNS ||--|| KPI_SUMMARIES : summarizes
    SIMULATION_RUNS ||--o{ ALERTS : raises
    BASE_STATIONS ||--o{ ENERGY_CONSUMPTION_RECORDS : "measured for"
    CELLS ||--o{ TRAFFIC_LOAD_RECORDS : "measured for"
    AI_MODELS ||--o{ AI_PREDICTIONS : generates
    AI_MODELS ||--o{ AI_RECOMMENDATIONS : generates
```

Core tables:

| Table | Key Columns | Purpose |
|---|---|---|
| `users` | id, email, password_hash, role, created_at | Auth & RBAC |
| `regions` | id, name, country, timezone | Geographic scope for a topology |
| `grid_carbon_intensity` | id, region_id, timestamp/hour_of_day, gco2_per_kwh | Time-varying carbon intensity used by the Carbon Model |
| `network_topologies` | id, name, region_id, created_by, created_at | A designed network scenario |
| `base_stations` | id, topology_id, name, type (macro/micro/pico/femto), technology (4G/5G/6G), lat, lon, max_tx_power_w, min_tx_power_w, coverage_radius_m, status | Simulated RAN node |
| `cells` | id, base_station_id, cell_id, frequency_band, bandwidth_mhz, sector, azimuth | Sector/carrier under a base station |
| `traffic_profiles` | id, name, profile_type, hourly_pattern (JSONB), noise_std | Reusable diurnal traffic scenario |
| `simulation_runs` | id, topology_id, traffic_profile_id, name, ai_enabled, ai_model_version, seed, step_size_min, horizon_hours, status, started_at, completed_at, created_by | One simulation execution (Baseline or AI-Optimized) |
| `traffic_load_records` | id, simulation_run_id, cell_id, step_index, prb_utilization_pct, active_users, throughput_mbps | Per-step, per-cell traffic KPI |
| `energy_consumption_records` | id, simulation_run_id, base_station_id, step_index, power_watts, energy_kwh, power_state | Per-step, per-base-station energy |
| `carbon_emission_records` | id, simulation_run_id, base_station_id, step_index, co2_grams, grid_carbon_intensity | Per-step CO₂ derived from energy × grid intensity |
| `ai_models` | id, name, model_type (forecaster/classifier/clusterer/anomaly), algorithm, version, trained_at, metrics (JSONB), artifact_path, status (staging/active/archived) | AI model registry |
| `ai_predictions` | id, simulation_run_id, model_id, base_station_id/cell_id, step_index, prediction_type, predicted_value (JSONB), confidence | Logged model outputs, for evaluation & drift analysis |
| `ai_recommendations` | id, simulation_run_id, base_station_id, step_index, action (sleep/wake/power_reduce/cell_zoom/offload), reason, expected_energy_saving_kwh, applied (bool) | Closed-loop control decisions |
| `kpi_summaries` | id, simulation_run_id (1:1), total_energy_kwh, total_co2_kg, baseline_energy_kwh, energy_saving_pct, co2_saving_kg, avg_prb_utilization, sla_violations | Aggregated headline results per run |
| `alerts` | id, simulation_run_id, base_station_id, severity, message, created_at | Anomaly/threshold notifications |

Indexing notes: composite indexes on `(simulation_run_id, step_index)` for all time-series tables to support fast range scans when streaming/aggregating results; `(simulation_run_id, base_station_id)` for per-node drill-downs.

---

## 5. REST APIs

Base path: `/api/v1`. Auth: OAuth2 password flow + JWT Bearer. All list endpoints support pagination (`?page=&size=`) and filtering.

**Auth**
| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Create user account |
| POST | `/auth/login` | Authenticate, issue access + refresh JWT |
| POST | `/auth/refresh` | Rotate access token |
| GET | `/auth/me` | Current user profile |

**Regions**
| Method | Endpoint | Description |
|---|---|---|
| GET | `/regions` | List regions |
| POST | `/regions` | Create region |
| GET | `/regions/{regionId}/carbon-intensity` | Time-series grid carbon intensity |

**Topologies**
| Method | Endpoint | Description |
|---|---|---|
| GET | `/topologies` | List topologies |
| POST | `/topologies` | Create topology |
| GET | `/topologies/{topologyId}` | Topology detail (with base stations) |
| PUT | `/topologies/{topologyId}` | Update topology |
| DELETE | `/topologies/{topologyId}` | Delete topology |
| POST | `/topologies/{topologyId}/clone` | Duplicate as a new scenario |

**Base Stations & Cells**
| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/topologies/{topologyId}/base-stations` | List/create base stations in a topology |
| GET/PUT/DELETE | `/base-stations/{id}` | Read/update/delete a base station |
| PATCH | `/base-stations/{id}/state` | Manual power-state override (what-if testing) |
| GET/POST | `/base-stations/{id}/cells` | List/create cells |
| PUT/DELETE | `/cells/{id}` | Update/delete a cell |

**Traffic Profiles**
| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/traffic-profiles` | List/create scenarios |
| GET/PUT/DELETE | `/traffic-profiles/{id}` | Manage a scenario |

**Simulations**
| Method | Endpoint | Description |
|---|---|---|
| GET | `/simulations` | List runs (filter by topology/status) |
| POST | `/simulations` | Create & launch a run (topology, traffic profile, aiEnabled, horizon, step size, seed) |
| GET | `/simulations/{runId}` | Run metadata |
| GET | `/simulations/{runId}/status` | Poll progress (percent complete) |
| POST | `/simulations/{runId}/stop` | Cancel a running simulation |
| DELETE | `/simulations/{runId}` | Delete a run and its results |
| POST | `/simulations/compare` | Compare two runs (e.g. Baseline vs AI-Optimized) |

**Simulation Results**
| Method | Endpoint | Description |
|---|---|---|
| GET | `/simulations/{runId}/results/energy` | Energy time-series |
| GET | `/simulations/{runId}/results/carbon` | CO₂ time-series |
| GET | `/simulations/{runId}/results/traffic` | Traffic/PRB time-series |
| GET | `/simulations/{runId}/results/base-stations/{bsId}` | Per-node drill-down |
| GET | `/simulations/{runId}/results/kpi-summary` | Headline energy/CO₂ savings |
| GET | `/simulations/{runId}/alerts` | Anomalies raised during the run |

**AI**
| Method | Endpoint | Description |
|---|---|---|
| GET | `/ai/models` | Model registry list |
| GET | `/ai/models/{modelId}` | Model detail & metrics |
| POST | `/ai/models/{modelId}/train` | Trigger offline (re)training |
| POST | `/ai/models/{modelId}/activate` | Promote a trained model to active |
| GET | `/simulations/{runId}/ai/predictions` | Logged predictions for a run |
| GET | `/simulations/{runId}/ai/recommendations` | Logged control actions for a run |

**Dashboard**
| Method | Endpoint | Description |
|---|---|---|
| GET | `/dashboard/summary` | Fleet-wide headline KPIs |
| GET | `/dashboard/energy-trend` | Cross-run energy trend |
| GET | `/dashboard/carbon-trend` | Cross-run CO₂ trend |

**Real-time**
| Protocol | Endpoint | Description |
|---|---|---|
| WS | `/ws/simulations/{runId}` | Streams per-step metrics while a run executes |

---

## 6. Simulation Architecture (Pure Python)

**Model:** discrete, fixed time-step simulation over a configurable horizon (e.g. 24h/7d at 1–15 minute resolution), deterministic given a seed.

**Per-step pipeline** (`simulation/engine`):

1. **Traffic generation** — each cell's load is produced by a `TrafficGenerator` combining the assigned `TrafficProfile`'s diurnal curve with stochastic noise (bounded random walk), yielding PRB utilization / active users / throughput.
2. **KPI computation** — aggregate cell-level traffic into base-station-level demand.
3. **Control decision** — for each base station:
   - **Baseline run:** a deterministic `RuleBasedPolicy` (e.g. "sleep if utilization < 5% for N consecutive steps") is applied.
   - **AI-Optimized run:** the engine calls the **AI Engine's** inference service with current + predicted-next-step features, receiving a recommended `Action` (stay active / reduce power / micro-sleep / deep-sleep / wake) constrained by SLA (max utilization/latency thresholds).
4. **State transition** — the `BaseStationStateMachine` validates and applies the transition (`ACTIVE_FULL → ACTIVE_LOW_POWER → MICRO_SLEEP → DEEP_SLEEP/OFF`, and reverse on demand spikes).
5. **Power computation** — `PowerModel` computes instantaneous power draw per base station using an empirical, load-dependent formula plus a fixed low baseline power per sleep state; integrated over the step duration to yield energy (kWh).
6. **Carbon computation** — `CarbonModel` converts energy to CO₂ using the region's time-varying grid carbon intensity for that step.
7. **Persistence** — step results are buffered and written to PostgreSQL in batches (to avoid per-step round-trips).
8. **Live progress** — the engine emits a progress event consumed by the WebSocket gateway after each batch.

**Extensibility points:** pluggable `TrafficGenerator`, `PowerModel`, and `Policy` implementations selected by scenario config, enabling future 6G-specific extensions (e.g. cell zooming/breathing, coordinated multi-cell sleep, renewable-energy-aware scheduling) without touching the engine core.

**Execution model:** the engine is a plain, synchronous, CPU-bound Python component with zero web-framework dependencies (independently unit-testable); the backend's `SimulationService` runs it off the asyncio event loop via an executor/worker so multiple runs can execute concurrently.

---

## 7. AI Architecture (Scikit-learn)

Four cooperating models, all served through a single `AIEngine` inference facade called by the Simulation Engine at each control decision point:

| Model | Algorithm | Task | Input Features | Output |
|---|---|---|---|---|
| **Traffic Forecaster** | `RandomForestRegressor` / `GradientBoostingRegressor` | Predict next-step PRB utilization & active users per cell | time-of-day, day-of-week, rolling averages, cell historical load | Predicted load (continuous) |
| **Sleep-Mode Decision Classifier** | `RandomForestClassifier` / `LogisticRegression` | Choose the optimal base-station power state | predicted load, current state, neighbour load (for coverage backup), SLA thresholds | Recommended `BaseStationState` |
| **Base Station Clusterer** | `KMeans` / `DBSCAN` | Group base stations with similar traffic patterns to enable coordinated sleep scheduling ("cell zooming") | historical daily load curve (vectorised) | Cluster label |
| **Anomaly Detector** | `IsolationForest` | Flag abnormal energy or traffic patterns for alerting | energy, load, power-state deltas | Anomaly score / flag |

**Pipeline stages:**

- **Feature Engineering** (`ai/feature_engineering`) — builds model-ready feature vectors from historical `traffic_load_records` / `energy_consumption_records`, shared between training and inference to avoid train/serve skew.
- **Training** (`ai/training`) — offline pipelines run against historical/baseline simulation data; train/test split + k-fold cross-validation; metrics logged (MAE/RMSE for regressors, F1/ROC-AUC for classifiers, silhouette score for clustering).
- **Model Registry** (`ai/registry`, table `ai_models`) — each trained model is versioned and persisted (`joblib`) with metadata and metrics; only one `active` version per `model_type` is served at a time; `staging` versions can be evaluated before promotion.
- **Inference** (`ai/inference`) — low-latency prediction service loaded into process memory, called synchronously by the Simulation Engine on every control-decision step (the "Near-RT loop").
- **Monitoring/Retraining** — prediction/actuals are logged (`ai_predictions`) to support offline drift analysis; retraining is triggered manually via the AI Lab UI/API in this MVP (an automated drift-triggered retrain job is a documented future-work extension for the thesis).

**Closed-loop framing (6G/O-RAN-inspired):** offline training = **Non-Real-Time control loop**; per-step inference inside a running simulation = **Near-Real-Time control loop** — giving the "AI-native" claim a concrete architectural grounding.

---

## 8. Module Dependency Diagram

```mermaid
graph TD
    subgraph Client
        A[Angular 20 SPA<br/>Material + Chart.js]
    end

    subgraph Backend["FastAPI Backend"]
        B[API Layer<br/>REST Routers + WebSocket Gateway]
        C[Service Layer<br/>Simulation / AI / Topology / Auth / Dashboard]
        D[Domain Layer<br/>Core Entities and Enums]
        E[Repository Layer<br/>SQLAlchemy Repositories]
    end

    subgraph Engines["Compute Engines (framework-free)"]
        F[Simulation Engine<br/>Pure Python]
        G[AI Engine<br/>Scikit-learn]
    end

    H[(PostgreSQL)]

    A -- HTTPS / REST --> B
    A <-- WebSocket --> B
    B --> C
    C --> D
    C --> E
    C --> F
    C --> G
    F -- features / state --> G
    G -- recommended action --> F
    F --> E
    G --> E
    E --> H
```

---

## 9. Class Diagram

```mermaid
classDiagram
    class NetworkTopology {
        +UUID id
        +string name
        +UUID regionId
        +List~BaseStation~ baseStations
        addBaseStation()
        removeBaseStation()
    }

    class BaseStation {
        +UUID id
        +string name
        +BaseStationType type
        +float latitude
        +float longitude
        +float maxTxPowerW
        +float minTxPowerW
        +BaseStationState state
        +List~Cell~ cells
        transitionState(newState)
        currentPowerDraw() float
    }

    class Cell {
        +UUID id
        +string cellId
        +float frequencyBandMHz
        +float bandwidthMHz
        +float prbUtilizationPct
    }

    class TrafficProfile {
        +UUID id
        +string name
        +ProfileType type
        generateLoad(step) float
    }

    class SimulationRun {
        +UUID id
        +UUID topologyId
        +bool aiEnabled
        +RunStatus status
        +datetime startedAt
        +datetime completedAt
    }

    class SimulationEngine {
        -NetworkTopology topology
        -TrafficProfile trafficProfile
        -PowerModel powerModel
        -CarbonModel carbonModel
        -AIEngine aiEngine
        runStep(t) StepResult
        run(horizon) SimulationRun
    }

    class PowerModel {
        +float p0Watts
        +float loadCoefficient
        computePower(baseStation, load) float
    }

    class CarbonModel {
        +float gridCarbonIntensity
        computeEmissions(energyKwh) float
    }

    class AIEngine {
        -TrafficForecaster forecaster
        -SleepDecisionClassifier classifier
        -BaseStationClusterer clusterer
        -AnomalyDetector anomalyDetector
        recommendAction(baseStation, features) Action
        predictLoad(cell, horizon) float
    }

    class TrafficForecaster {
        train(X, y)
        predict(features) float
    }

    class SleepDecisionClassifier {
        train(X, y)
        predict(features) BaseStationState
    }

    class BaseStationClusterer {
        fit(X)
        predict(X) int
    }

    class AnomalyDetector {
        fit(X)
        predict(X) bool
    }

    class SimulationService {
        -SimulationRepository repo
        -SimulationEngine engine
        startRun(config) SimulationRun
        getResults(runId) KpiSummary
    }

    class BaseStationRepository {
        save(baseStation)
        findByTopology(topologyId) List~BaseStation~
    }

    class SimulationRepository {
        save(run)
        findById(id) SimulationRun
    }

    NetworkTopology "1" *-- "many" BaseStation
    BaseStation "1" *-- "many" Cell
    SimulationRun --> NetworkTopology
    SimulationEngine --> PowerModel
    SimulationEngine --> CarbonModel
    SimulationEngine --> AIEngine
    SimulationEngine --> TrafficProfile
    AIEngine --> TrafficForecaster
    AIEngine --> SleepDecisionClassifier
    AIEngine --> BaseStationClusterer
    AIEngine --> AnomalyDetector
    SimulationService --> SimulationEngine
    SimulationService --> SimulationRepository
    SimulationService --> BaseStationRepository
```

---

## 10. Sequence Diagram — "Run AI-Optimized Simulation"

```mermaid
sequenceDiagram
    actor U as User
    participant UI as Angular UI
    participant API as FastAPI API
    participant SS as SimulationService
    participant SE as SimulationEngine
    participant AI as AI Engine
    participant DB as PostgreSQL
    participant WS as WebSocket Gateway

    U->>UI: Configure scenario (topology, traffic, AI on)
    UI->>API: POST /api/v1/simulations
    API->>SS: startRun(config)
    SS->>DB: INSERT simulation_runs (status=PENDING)
    SS-->>API: runId
    API-->>UI: 202 Accepted {runId}
    API->>SS: execute(runId) [background task]

    loop for each time step
        SS->>SE: runStep(t)
        SE->>SE: generate traffic load per cell
        SE->>AI: recommendAction(baseStation, features)
        AI-->>SE: recommended action + confidence
        SE->>SE: apply state transition, compute power & CO2
        SE->>DB: batch insert step results
        SE-->>SS: StepResult
        SS->>WS: publish progress(runId, stepMetrics)
        WS-->>UI: push live update
        UI->>UI: update Chart.js graphs
    end

    SE-->>SS: run complete + KPI summary
    SS->>DB: UPDATE simulation_runs (status=COMPLETED)
    SS->>WS: publish completion event
    WS-->>UI: notify completion
    U->>UI: Open results view
    UI->>API: GET /simulations/{runId}/results/kpi-summary
    API->>SS: getResults(runId)
    SS->>DB: SELECT aggregated results
    DB-->>SS: rows
    SS-->>API: KpiSummary (energy, CO2, savings vs baseline)
    API-->>UI: 200 OK
    UI-->>U: Render Baseline-vs-AI comparison dashboard
```

---

## 11. Deployment Architecture

```mermaid
graph TB
    subgraph Client Tier
        Browser[User Browser]
    end

    subgraph Edge
        LB[Nginx / Traefik<br/>TLS termination + reverse proxy]
    end

    subgraph "App Tier (Docker Compose / Kubernetes)"
        FE[Frontend Container<br/>Angular build on Nginx]
        BE1[Backend Container 1<br/>FastAPI + Uvicorn]
        BE2[Backend Container 2<br/>FastAPI + Uvicorn]
        REDIS[(Redis<br/>WS pub/sub + cache)]
    end

    subgraph Data Tier
        PG[(PostgreSQL Primary)]
        PGR[(PostgreSQL Read Replica - optional)]
        VOL[(Volume: AI model artifacts)]
    end

    subgraph Observability
        PROM[Prometheus]
        GRAF[Grafana]
        LOGS[Centralized logs - Loki/ELK]
    end

    subgraph "CI/CD"
        GH[GitHub Actions]
        REG[Container Registry]
    end

    Browser -->|HTTPS| LB
    LB --> FE
    LB -->|/api| BE1
    LB -->|/api| BE2
    LB -->|/ws| BE1
    LB -->|/ws| BE2
    BE1 --> REDIS
    BE2 --> REDIS
    BE1 --> PG
    BE2 --> PG
    BE1 --> VOL
    BE2 --> VOL
    PG -.replication.-> PGR
    BE1 --> PROM
    BE2 --> PROM
    PROM --> GRAF
    BE1 --> LOGS
    BE2 --> LOGS
    GH --> REG
    REG -.deploy.-> FE
    REG -.deploy.-> BE1
    REG -.deploy.-> BE2
```

**Environments:**

| Environment | Topology | Notes |
|---|---|---|
| **Local / Dev** | `docker-compose.yml` — frontend, backend (single replica), PostgreSQL, no LB/TLS | Used for day-to-day MSc development & demos |
| **Staging** | Same containers on a single cloud VM or small managed-Kubernetes namespace, TLS via Let's Encrypt | Seeded with representative topologies for supervisor/viva demos |
| **Production/Demo** | Kubernetes (Deployments, Services, Ingress, HPA on backend CPU), managed PostgreSQL (e.g. RDS/Azure Database for PostgreSQL), object/volume storage for AI artifacts | Optional — documented as the scale-out path in the thesis |

**Security:** HTTPS everywhere (TLS terminated at the edge), JWT bearer auth between SPA and API, CORS locked to the frontend origin, secrets injected via environment variables/secret manager (never committed), least-privilege DB role for the backend service account.

**Observability:** structured JSON logs, `/metrics` endpoint scraped by Prometheus (request latency, simulation throughput, active WebSocket connections), Grafana dashboards, liveness/readiness probes on the backend for orchestrator health checks.

**CI/CD:** GitHub Actions — lint + unit tests (frontend & backend) → build Docker images → push to registry → deploy to staging automatically on `main`, promote to production manually/tag-gated.
