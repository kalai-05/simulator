-- =====================================================================
-- AI-Native 6G Green Network Simulator for Climate Change Mitigation
-- PostgreSQL Schema — Users, BaseStations, TrafficLogs, EnergyLogs,
--                      CarbonLogs, SimulationRuns, SimulationResults,
--                      AI_Decisions
--
-- See docs/DATABASE_DESIGN.md for the accompanying ER diagram and
-- design rationale (normalization, indexing strategy, FK semantics).
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- Extensions
-- ---------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()

-- ---------------------------------------------------------------------
-- Enumerated types
-- ---------------------------------------------------------------------
CREATE TYPE user_role AS ENUM ('admin', 'researcher', 'viewer');

CREATE TYPE base_station_type AS ENUM ('macro', 'micro', 'pico', 'femto');
CREATE TYPE base_station_technology AS ENUM ('4G', '5G', '6G');
CREATE TYPE base_station_status AS ENUM ('active', 'sleep', 'off', 'maintenance');

CREATE TYPE power_state AS ENUM (
    'active_full', 'active_low_power', 'micro_sleep', 'deep_sleep', 'off'
);

CREATE TYPE simulation_status AS ENUM (
    'pending', 'running', 'completed', 'failed', 'cancelled'
);

CREATE TYPE ai_action AS ENUM (
    'stay_active', 'reduce_power', 'micro_sleep', 'deep_sleep',
    'wake_up', 'offload_traffic'
);

-- ---------------------------------------------------------------------
-- Utility trigger: auto-maintain updated_at columns
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================
-- 1. users
-- =====================================================================
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(255) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    full_name       VARCHAR(150),
    role            user_role NOT NULL DEFAULT 'viewer',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at      TIMESTAMPTZ,

    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT chk_users_email_format
        CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
);

CREATE INDEX idx_users_role ON users (role) WHERE deleted_at IS NULL;

CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE users IS
    'Platform accounts: researchers who design topologies and launch simulations.';

-- =====================================================================
-- 2. base_stations
-- =====================================================================
CREATE TABLE base_stations (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(150) NOT NULL,
    station_type        base_station_type NOT NULL,
    technology          base_station_technology NOT NULL DEFAULT '6G',
    latitude            NUMERIC(9,6) NOT NULL,
    longitude           NUMERIC(9,6) NOT NULL,
    max_tx_power_w      NUMERIC(7,2) NOT NULL,
    min_tx_power_w      NUMERIC(7,2) NOT NULL,
    coverage_radius_m   NUMERIC(9,2) NOT NULL DEFAULT 500,
    status              base_station_status NOT NULL DEFAULT 'active',
    region              VARCHAR(100),
    created_by          UUID REFERENCES users (id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at          TIMESTAMPTZ,

    CONSTRAINT chk_bs_power_range
        CHECK (min_tx_power_w >= 0 AND min_tx_power_w <= max_tx_power_w),
    CONSTRAINT chk_bs_latitude CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT chk_bs_longitude CHECK (longitude BETWEEN -180 AND 180)
);

CREATE INDEX idx_base_stations_status ON base_stations (status) WHERE deleted_at IS NULL;
CREATE INDEX idx_base_stations_region ON base_stations (region);
CREATE INDEX idx_base_stations_type ON base_stations (station_type);

CREATE TRIGGER trg_base_stations_updated_at
    BEFORE UPDATE ON base_stations
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE base_stations IS
    'Simulated 6G RAN nodes placed within a network topology.';

-- =====================================================================
-- 3. simulation_runs
-- =====================================================================
CREATE TABLE simulation_runs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(150) NOT NULL,
    created_by          UUID REFERENCES users (id) ON DELETE SET NULL,
    ai_enabled          BOOLEAN NOT NULL DEFAULT FALSE,
    seed                INTEGER NOT NULL DEFAULT 42,
    step_size_minutes   SMALLINT NOT NULL DEFAULT 15,
    horizon_hours       SMALLINT NOT NULL DEFAULT 24,
    scenario_config     JSONB NOT NULL DEFAULT '{}'::JSONB,
    status              simulation_status NOT NULL DEFAULT 'pending',
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT chk_sim_horizon_positive CHECK (horizon_hours > 0),
    CONSTRAINT chk_sim_step_positive CHECK (step_size_minutes > 0),
    CONSTRAINT chk_sim_time_order
        CHECK (completed_at IS NULL OR started_at IS NULL OR completed_at >= started_at)
);

CREATE INDEX idx_simulation_runs_status ON simulation_runs (status);
CREATE INDEX idx_simulation_runs_created_by ON simulation_runs (created_by);
CREATE INDEX idx_simulation_runs_created_at ON simulation_runs (created_at DESC);
CREATE INDEX idx_simulation_runs_scenario_config_gin ON simulation_runs USING GIN (scenario_config);

COMMENT ON TABLE simulation_runs IS
    'One execution of the simulation engine (Baseline or AI-Optimized) over a topology.';
COMMENT ON COLUMN simulation_runs.scenario_config IS
    'Topology snapshot, traffic-profile parameters and run configuration as JSON.';

-- =====================================================================
-- 4. traffic_logs  (high-volume time-series)
-- =====================================================================
CREATE TABLE traffic_logs (
    id                      BIGSERIAL PRIMARY KEY,
    simulation_run_id       UUID NOT NULL REFERENCES simulation_runs (id) ON DELETE CASCADE,
    base_station_id         UUID NOT NULL REFERENCES base_stations (id) ON DELETE RESTRICT,
    time_step               INTEGER NOT NULL,
    recorded_at             TIMESTAMPTZ NOT NULL,
    active_users            INTEGER NOT NULL DEFAULT 0,
    prb_utilization_pct     NUMERIC(5,2) NOT NULL,
    throughput_mbps         NUMERIC(10,2) NOT NULL DEFAULT 0,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT chk_traffic_prb_range CHECK (prb_utilization_pct BETWEEN 0 AND 100),
    CONSTRAINT chk_traffic_users_nonneg CHECK (active_users >= 0),
    CONSTRAINT uq_traffic_step UNIQUE (simulation_run_id, base_station_id, time_step)
);

CREATE INDEX idx_traffic_logs_run_station_step
    ON traffic_logs (simulation_run_id, base_station_id, time_step);
CREATE INDEX idx_traffic_logs_recorded_at_brin
    ON traffic_logs USING BRIN (recorded_at);

COMMENT ON TABLE traffic_logs IS
    'Per-step, per-base-station traffic/PRB KPIs generated during a simulation run.';

-- =====================================================================
-- 5. energy_logs  (high-volume time-series)
-- =====================================================================
CREATE TABLE energy_logs (
    id                  BIGSERIAL PRIMARY KEY,
    simulation_run_id   UUID NOT NULL REFERENCES simulation_runs (id) ON DELETE CASCADE,
    base_station_id     UUID NOT NULL REFERENCES base_stations (id) ON DELETE RESTRICT,
    time_step           INTEGER NOT NULL,
    recorded_at         TIMESTAMPTZ NOT NULL,
    power_watts         NUMERIC(8,2) NOT NULL,
    energy_kwh          NUMERIC(12,6) NOT NULL,
    power_state         power_state NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT chk_energy_power_nonneg CHECK (power_watts >= 0),
    CONSTRAINT chk_energy_kwh_nonneg CHECK (energy_kwh >= 0),
    CONSTRAINT uq_energy_step UNIQUE (simulation_run_id, base_station_id, time_step)
);

CREATE INDEX idx_energy_logs_run_station_step
    ON energy_logs (simulation_run_id, base_station_id, time_step);
CREATE INDEX idx_energy_logs_recorded_at_brin
    ON energy_logs USING BRIN (recorded_at);
CREATE INDEX idx_energy_logs_power_state ON energy_logs (power_state);

COMMENT ON TABLE energy_logs IS
    'Per-step, per-base-station power draw and energy consumption.';

-- =====================================================================
-- 6. carbon_logs  (high-volume time-series)
-- =====================================================================
CREATE TABLE carbon_logs (
    id                                 BIGSERIAL PRIMARY KEY,
    simulation_run_id                  UUID NOT NULL REFERENCES simulation_runs (id) ON DELETE CASCADE,
    base_station_id                    UUID NOT NULL REFERENCES base_stations (id) ON DELETE RESTRICT,
    energy_log_id                      BIGINT REFERENCES energy_logs (id) ON DELETE SET NULL,
    time_step                          INTEGER NOT NULL,
    recorded_at                        TIMESTAMPTZ NOT NULL,
    grid_carbon_intensity_gco2_kwh     NUMERIC(8,2) NOT NULL,
    co2_emitted_grams                  NUMERIC(14,4) NOT NULL,
    created_at                         TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT chk_carbon_intensity_nonneg CHECK (grid_carbon_intensity_gco2_kwh >= 0),
    CONSTRAINT chk_carbon_co2_nonneg CHECK (co2_emitted_grams >= 0),
    CONSTRAINT uq_carbon_step UNIQUE (simulation_run_id, base_station_id, time_step)
);

CREATE INDEX idx_carbon_logs_run_station_step
    ON carbon_logs (simulation_run_id, base_station_id, time_step);
CREATE INDEX idx_carbon_logs_recorded_at_brin
    ON carbon_logs USING BRIN (recorded_at);

COMMENT ON TABLE carbon_logs IS
    'Per-step CO2 emissions derived from energy_logs and the regional grid carbon intensity.';

-- =====================================================================
-- 7. simulation_results  (1:1 aggregate summary per run)
-- =====================================================================
CREATE TABLE simulation_results (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_run_id           UUID NOT NULL UNIQUE REFERENCES simulation_runs (id) ON DELETE CASCADE,
    total_energy_kwh            NUMERIC(14,4) NOT NULL,
    total_co2_kg                NUMERIC(14,4) NOT NULL,
    baseline_energy_kwh         NUMERIC(14,4),
    energy_saving_pct           NUMERIC(6,2),
    co2_saving_kg                NUMERIC(14,4),
    avg_prb_utilization_pct     NUMERIC(5,2),
    sla_violations               INTEGER NOT NULL DEFAULT 0,
    generated_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT chk_results_energy_nonneg CHECK (total_energy_kwh >= 0),
    CONSTRAINT chk_results_co2_nonneg CHECK (total_co2_kg >= 0),
    CONSTRAINT chk_results_sla_nonneg CHECK (sla_violations >= 0)
);

COMMENT ON TABLE simulation_results IS
    'Aggregated headline KPIs for a completed simulation run (one row per run).';

-- =====================================================================
-- 8. ai_decisions
-- =====================================================================
CREATE TABLE ai_decisions (
    id                              BIGSERIAL PRIMARY KEY,
    simulation_run_id               UUID NOT NULL REFERENCES simulation_runs (id) ON DELETE CASCADE,
    base_station_id                 UUID NOT NULL REFERENCES base_stations (id) ON DELETE RESTRICT,
    time_step                       INTEGER NOT NULL,
    recorded_at                     TIMESTAMPTZ NOT NULL,
    model_name                      VARCHAR(100) NOT NULL,
    model_version                   VARCHAR(50) NOT NULL,
    recommended_action              ai_action NOT NULL,
    confidence_score                NUMERIC(5,4) NOT NULL,
    predicted_load_pct              NUMERIC(5,2),
    expected_energy_saving_kwh      NUMERIC(10,4),
    applied                         BOOLEAN NOT NULL DEFAULT TRUE,
    reason                          TEXT,
    created_at                      TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT chk_ai_confidence_range CHECK (confidence_score BETWEEN 0 AND 1),
    CONSTRAINT uq_ai_decision_step UNIQUE (simulation_run_id, base_station_id, time_step)
);

CREATE INDEX idx_ai_decisions_run_station_step
    ON ai_decisions (simulation_run_id, base_station_id, time_step);
CREATE INDEX idx_ai_decisions_action ON ai_decisions (recommended_action);
CREATE INDEX idx_ai_decisions_model ON ai_decisions (model_name, model_version);

COMMENT ON TABLE ai_decisions IS
    'Logged control decisions recommended by the AI engine at each simulation time step.';

COMMIT;
