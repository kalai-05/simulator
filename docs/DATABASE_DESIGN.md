# Database Design — AI-Native 6G Green Network Simulator

**Engine:** PostgreSQL 15+
**Scope:** `Users`, `BaseStations`, `TrafficLogs`, `EnergyLogs`, `CarbonLogs`, `SimulationRuns`, `SimulationResults`, `AI_Decisions`
**DDL:** [`database/init/schema.sql`](../database/init/schema.sql)

This is the authoritative, production-scoped schema for the platform. It consolidates the broader conceptual model in [`ARCHITECTURE.md`](ARCHITECTURE.md) (§4) into the eight core tables required to run and analyse simulations; topology/region/traffic-profile concepts are folded into `BaseStations` and `SimulationRuns.scenario_config` for this scope (see §6, Extension Points).

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ BASE_STATIONS : "registers (optional)"
    USERS ||--o{ SIMULATION_RUNS : "launches"
    SIMULATION_RUNS ||--o{ TRAFFIC_LOGS : produces
    SIMULATION_RUNS ||--o{ ENERGY_LOGS : produces
    SIMULATION_RUNS ||--o{ CARBON_LOGS : produces
    SIMULATION_RUNS ||--o{ AI_DECISIONS : produces
    SIMULATION_RUNS ||--|| SIMULATION_RESULTS : summarizes
    BASE_STATIONS ||--o{ TRAFFIC_LOGS : "measured for"
    BASE_STATIONS ||--o{ ENERGY_LOGS : "measured for"
    BASE_STATIONS ||--o{ CARBON_LOGS : "measured for"
    BASE_STATIONS ||--o{ AI_DECISIONS : "target of"
    ENERGY_LOGS ||--o{ CARBON_LOGS : "CO2 derived from"

    USERS {
        uuid id PK
        varchar email UK
        varchar password_hash
        user_role role
        boolean is_active
        timestamptz deleted_at
    }

    BASE_STATIONS {
        uuid id PK
        varchar name
        base_station_type station_type
        base_station_technology technology
        numeric latitude
        numeric longitude
        numeric max_tx_power_w
        numeric min_tx_power_w
        base_station_status status
        varchar region
        uuid created_by FK
        timestamptz deleted_at
    }

    SIMULATION_RUNS {
        uuid id PK
        varchar name
        uuid created_by FK
        boolean ai_enabled
        integer seed
        smallint step_size_minutes
        smallint horizon_hours
        jsonb scenario_config
        simulation_status status
        timestamptz started_at
        timestamptz completed_at
    }

    TRAFFIC_LOGS {
        bigint id PK
        uuid simulation_run_id FK
        uuid base_station_id FK
        int time_step
        timestamptz recorded_at
        integer active_users
        numeric prb_utilization_pct
        numeric throughput_mbps
    }

    ENERGY_LOGS {
        bigint id PK
        uuid simulation_run_id FK
        uuid base_station_id FK
        int time_step
        timestamptz recorded_at
        numeric power_watts
        numeric energy_kwh
        power_state power_state
    }

    CARBON_LOGS {
        bigint id PK
        uuid simulation_run_id FK
        uuid base_station_id FK
        bigint energy_log_id FK
        int time_step
        numeric grid_carbon_intensity_gco2_kwh
        numeric co2_emitted_grams
    }

    SIMULATION_RESULTS {
        uuid id PK
        uuid simulation_run_id FK "UK, 1:1"
        numeric total_energy_kwh
        numeric total_co2_kg
        numeric baseline_energy_kwh
        numeric energy_saving_pct
        numeric co2_saving_kg
        integer sla_violations
    }

    AI_DECISIONS {
        bigint id PK
        uuid simulation_run_id FK
        uuid base_station_id FK
        int time_step
        timestamptz recorded_at
        varchar model_name
        varchar model_version
        ai_action recommended_action
        numeric confidence_score
        boolean applied
    }
```

---

## 2. Table Specifications

### 2.1 `users`

| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | **PK**, default `gen_random_uuid()` |
| `email` | `VARCHAR(255)` | **Unique**, `NOT NULL`, format-checked |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` (bcrypt/argon2 hash, never plaintext) |
| `full_name` | `VARCHAR(150)` | nullable |
| `role` | `user_role` ENUM | `NOT NULL DEFAULT 'viewer'` (`admin`/`researcher`/`viewer`) |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | audit timestamps, `updated_at` auto-maintained by trigger |
| `deleted_at` | `TIMESTAMPTZ` | nullable — soft delete |

**Indexes:** unique index on `email` (from constraint); partial index on `role` for active users.

### 2.2 `base_stations`

| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | **PK** |
| `name` | `VARCHAR(150)` | `NOT NULL` |
| `station_type` | `base_station_type` ENUM | `NOT NULL` (`macro`/`micro`/`pico`/`femto`) |
| `technology` | `base_station_technology` ENUM | `NOT NULL DEFAULT '6G'` |
| `latitude`, `longitude` | `NUMERIC(9,6)` | `NOT NULL`, range-checked |
| `max_tx_power_w`, `min_tx_power_w` | `NUMERIC(7,2)` | `NOT NULL`, `min <= max` checked |
| `coverage_radius_m` | `NUMERIC(9,2)` | `NOT NULL DEFAULT 500` |
| `status` | `base_station_status` ENUM | `NOT NULL DEFAULT 'active'` |
| `region` | `VARCHAR(100)` | nullable — reporting/grouping key |
| `created_by` | `UUID` | **FK →** `users.id`, `ON DELETE SET NULL` |
| `deleted_at` | `TIMESTAMPTZ` | soft delete (logs must survive station edits) |

**Indexes:** `status` (partial, live rows), `region`, `station_type`.

### 2.3 `simulation_runs`

| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | **PK** |
| `name` | `VARCHAR(150)` | `NOT NULL` |
| `created_by` | `UUID` | **FK →** `users.id`, `ON DELETE SET NULL` |
| `ai_enabled` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` — Baseline vs AI-Optimized |
| `seed` | `INTEGER` | reproducibility |
| `step_size_minutes`, `horizon_hours` | `SMALLINT` | `NOT NULL`, `> 0` checked |
| `scenario_config` | `JSONB` | topology snapshot + traffic-profile parameters |
| `status` | `simulation_status` ENUM | `pending`/`running`/`completed`/`failed`/`cancelled` |
| `started_at`, `completed_at` | `TIMESTAMPTZ` | nullable, order-checked |

**Indexes:** `status`, `created_by`, `created_at DESC`, GIN on `scenario_config`.

### 2.4 `traffic_logs` / `energy_logs` / `carbon_logs` (time-series)

All three share the same shape: high-volume, append-only, one row per `(simulation_run_id, base_station_id, time_step)`.

| Column | Type | Notes |
|---|---|---|
| `id` | `BIGSERIAL` | **PK** — sequential surrogate key, cheaper than UUID at this volume |
| `simulation_run_id` | `UUID` | **FK →** `simulation_runs.id`, `ON DELETE CASCADE` (logs are meaningless without the run) |
| `base_station_id` | `UUID` | **FK →** `base_stations.id`, `ON DELETE RESTRICT` (preserve historical data) |
| `time_step` | `INTEGER` | index into the simulation horizon |
| `recorded_at` | `TIMESTAMPTZ` | wall-clock timestamp represented by that step |
| *(metric columns)* | see below | |
| `energy_log_id` *(carbon_logs only)* | `BIGINT` | **FK →** `energy_logs.id`, `ON DELETE SET NULL` — links the CO₂ figure to the exact energy reading it was derived from |

Metric columns:
- **`traffic_logs`**: `active_users INTEGER`, `prb_utilization_pct NUMERIC(5,2)` (0–100 checked), `throughput_mbps NUMERIC(10,2)`
- **`energy_logs`**: `power_watts NUMERIC(8,2)` (≥0), `energy_kwh NUMERIC(12,6)` (≥0), `power_state` ENUM (`active_full`/`active_low_power`/`micro_sleep`/`deep_sleep`/`off`)
- **`carbon_logs`**: `grid_carbon_intensity_gco2_kwh NUMERIC(8,2)` (≥0), `co2_emitted_grams NUMERIC(14,4)` (≥0)

**Constraints:** `UNIQUE (simulation_run_id, base_station_id, time_step)` on each — enforces one log per station per step (natural key), while the surrogate `id` remains the PK for stable referencing.

**Indexes:** composite `(simulation_run_id, base_station_id, time_step)` for drill-down queries; `BRIN` index on `recorded_at` (cheap, append-only time ordering — ideal for time-series at scale); `power_state` btree on `energy_logs`.

### 2.5 `simulation_results` (1:1 aggregate)

| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | **PK** |
| `simulation_run_id` | `UUID` | **FK →** `simulation_runs.id`, `UNIQUE`, `ON DELETE CASCADE` — enforces 1:1 |
| `total_energy_kwh`, `total_co2_kg` | `NUMERIC(14,4)` | `NOT NULL`, ≥0 checked |
| `baseline_energy_kwh`, `co2_saving_kg` | `NUMERIC(14,4)` | nullable (only set when compared against a baseline run) |
| `energy_saving_pct` | `NUMERIC(6,2)` | nullable |
| `avg_prb_utilization_pct` | `NUMERIC(5,2)` | nullable |
| `sla_violations` | `INTEGER` | `NOT NULL DEFAULT 0` |
| `generated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

**Indexes:** the `UNIQUE` constraint on `simulation_run_id` already provides the lookup index.

### 2.6 `ai_decisions`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGSERIAL` | **PK** |
| `simulation_run_id` | `UUID` | **FK →** `simulation_runs.id`, `ON DELETE CASCADE` |
| `base_station_id` | `UUID` | **FK →** `base_stations.id`, `ON DELETE RESTRICT` |
| `time_step`, `recorded_at` | as above | |
| `model_name`, `model_version` | `VARCHAR` | which scikit-learn model produced this decision |
| `recommended_action` | `ai_action` ENUM | `stay_active`/`reduce_power`/`micro_sleep`/`deep_sleep`/`wake_up`/`offload_traffic` |
| `confidence_score` | `NUMERIC(5,4)` | `0–1` checked |
| `predicted_load_pct` | `NUMERIC(5,2)` | nullable |
| `expected_energy_saving_kwh` | `NUMERIC(10,4)` | nullable |
| `applied` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` — did the engine actually apply it (vs. SLA veto) |
| `reason` | `TEXT` | free-text explanation, for thesis traceability/explainability |

**Constraints:** `UNIQUE (simulation_run_id, base_station_id, time_step)`.

**Indexes:** composite `(simulation_run_id, base_station_id, time_step)`, `recommended_action`, `(model_name, model_version)`.

---

## 3. Primary & Foreign Key Summary

| Table | Primary Key | Foreign Keys | On Delete |
|---|---|---|---|
| `users` | `id` (UUID) | — | — |
| `base_stations` | `id` (UUID) | `created_by → users.id` | `SET NULL` |
| `simulation_runs` | `id` (UUID) | `created_by → users.id` | `SET NULL` |
| `traffic_logs` | `id` (BIGSERIAL) | `simulation_run_id → simulation_runs.id`, `base_station_id → base_stations.id` | `CASCADE`, `RESTRICT` |
| `energy_logs` | `id` (BIGSERIAL) | `simulation_run_id → simulation_runs.id`, `base_station_id → base_stations.id` | `CASCADE`, `RESTRICT` |
| `carbon_logs` | `id` (BIGSERIAL) | `simulation_run_id → simulation_runs.id`, `base_station_id → base_stations.id`, `energy_log_id → energy_logs.id` | `CASCADE`, `RESTRICT`, `SET NULL` |
| `simulation_results` | `id` (UUID) | `simulation_run_id → simulation_runs.id` (UNIQUE) | `CASCADE` |
| `ai_decisions` | `id` (BIGSERIAL) | `simulation_run_id → simulation_runs.id`, `base_station_id → base_stations.id` | `CASCADE`, `RESTRICT` |

**Rationale for delete behaviour:** deleting a `simulation_run` cascades to everything it produced (logs, results, AI decisions) since that data has no meaning outside the run. Deleting a `base_station` is `RESTRICT`ed while historical logs reference it — the application should soft-delete (`deleted_at`) stations instead of hard-deleting, preserving scientific auditability of past runs. Deleting a `user` sets `created_by` to `NULL` rather than cascading, so simulation history and station ownership survive account removal.

---

## 4. Normalization

- **1NF** — every column is atomic and single-valued. The one intentional exception is `simulation_runs.scenario_config` (`JSONB`), which holds semi-structured run configuration (topology snapshot, traffic-profile parameters) that is written once and read as a whole, not queried column-by-column — a documented, deliberate use of PostgreSQL's native JSON type rather than a normalization violation.
- **2NF** — every table uses a single-column surrogate primary key (`UUID` or `BIGSERIAL`), so partial-key dependency is structurally impossible. Business-level uniqueness (one log per station per time step) is enforced separately via `UNIQUE (simulation_run_id, base_station_id, time_step)` constraints, not by making that tuple the primary key — this keeps foreign-key references stable and narrow (8 bytes) across the high-volume log tables.
- **3NF / BCNF** — no transitive dependencies: station attributes (`name`, power ratings, coordinates, `region`) live only in `base_stations` and are referenced by `base_station_id` from every log table, rather than being repeated on every log row. Similarly, user identity lives only in `users`. `carbon_logs` stores the carbon-intensity factor and computed CO₂ value (facts about that specific emission event) and *links to* `energy_logs` via `energy_log_id` rather than duplicating `energy_kwh`.
- **Deliberate denormalization — `simulation_results`**: this is a materialized summary/roll-up table, standard in analytical schemas, so dashboards don't have to `SUM()` millions of log rows on every page load. It is explicitly separated from the transactional log tables and is fully derivable from them (i.e., it is a cache, not a source of truth).

---

## 5. Indexing Strategy

| Pattern | Used for | Why |
|---|---|---|
| B-tree composite `(simulation_run_id, base_station_id, time_step)` | all log tables, `ai_decisions` | matches the dominant query pattern: "give me this run's time-series for this station" |
| `BRIN` on `recorded_at` | all log tables | append-only, naturally time-ordered data — BRIN gives near-B-tree query performance at a fraction of the storage/maintenance cost |
| Partial B-tree (`WHERE deleted_at IS NULL`) | `users.role`, `base_stations.status` | keeps hot indexes small by excluding soft-deleted rows |
| `GIN` on `scenario_config` | `simulation_runs` | supports ad-hoc JSONB containment queries (e.g. "find runs using traffic profile X") |
| Unique composite | log tables, `simulation_results.simulation_run_id` | enforces the natural-key business rule at the database layer, not just in application code |

---

## 6. Production & Scaling Notes

- **Surrogate keys:** `UUID` for entity tables (`users`, `base_stations`, `simulation_runs`, `simulation_results`) so IDs are safe to expose in URLs/APIs and mergeable across environments; `BIGSERIAL` for the four high-volume log/decision tables, where sequential integers keep indexes compact under millions of rows per run.
- **Soft deletes:** `users` and `base_stations` use `deleted_at` rather than hard deletes, since simulation history must remain queryable even after a station is removed from the live topology.
- **ENUM vs. `CHECK`:** fixed vocabularies (`role`, `station_type`, `status`, `power_state`, `ai_action`) are modelled as native `ENUM` types for storage efficiency and self-documentation. Trade-off: adding a new enum value requires `ALTER TYPE ... ADD VALUE`; if the AI action set is expected to change frequently during the project, swap to `VARCHAR + CHECK` for easier iteration.
- **Partitioning (future work):** at large simulation volumes, `traffic_logs`, `energy_logs`, `carbon_logs`, and `ai_decisions` are natural candidates for **range partitioning by `recorded_at`** (e.g. monthly) or **list partitioning by `simulation_run_id`**, enabling partition pruning and cheap bulk-drop of old runs. Not applied in the base script to keep it directly runnable; documented here as the scale-out path.
- **Auditing:** `created_at`/`updated_at` on mutable entities, with `updated_at` auto-maintained via a `BEFORE UPDATE` trigger (`set_updated_at()`), so the application layer never has to remember to set it.
