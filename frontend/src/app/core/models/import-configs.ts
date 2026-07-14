import { ImportConfig } from './bulk-import.model';

// Column contracts for each importable entity. `key` matches the backend
// create-schema field name exactly (app/schemas/*.py), so a valid row maps
// straight onto the API payload with no renaming.

const STATION_TYPES = ['macro', 'micro', 'pico', 'femto'] as const;
const TECHNOLOGIES = ['4G', '5G', '6G'] as const;
const POWER_STATES = ['active_full', 'active_low_power', 'micro_sleep', 'deep_sleep', 'off'] as const;

export const BASE_STATION_IMPORT: ImportConfig = {
  entitySingular: 'base station',
  entityPlural: 'base stations',
  fields: [
    { key: 'name', type: 'string', required: true, example: 'BS-North-01' },
    { key: 'station_type', type: 'enum', required: true, enumValues: STATION_TYPES, example: 'macro' },
    {
      key: 'technology',
      type: 'enum',
      required: false,
      enumValues: TECHNOLOGIES,
      example: '6G',
      hint: 'defaults to 6G',
    },
    { key: 'latitude', type: 'number', required: true, min: -90, max: 90, example: 12.9716, hint: '-90 to 90' },
    { key: 'longitude', type: 'number', required: true, min: -180, max: 180, example: 77.5946, hint: '-180 to 180' },
    { key: 'max_tx_power_w', type: 'number', required: true, min: 0, example: 40 },
    { key: 'min_tx_power_w', type: 'number', required: true, min: 0, example: 5, hint: 'must be <= max_tx_power_w' },
    { key: 'coverage_radius_m', type: 'number', required: false, min: 0, example: 500, hint: 'defaults to 500' },
    { key: 'region', type: 'string', required: false, example: 'South' },
  ],
};

export const SIMULATION_RUN_IMPORT: ImportConfig = {
  entitySingular: 'simulation run',
  entityPlural: 'simulation runs',
  fields: [
    { key: 'name', type: 'string', required: true, example: 'Nightly baseline sweep' },
    { key: 'ai_enabled', type: 'boolean', required: false, example: false, hint: 'true / false, defaults to false' },
    { key: 'seed', type: 'integer', required: false, example: 42, hint: 'defaults to 42' },
    { key: 'step_size_minutes', type: 'integer', required: false, example: 15, hint: '1-1440, defaults to 15' },
    { key: 'horizon_hours', type: 'integer', required: false, example: 24, hint: '1-8760, defaults to 24' },
  ],
};

// The three telemetry configs are keyed to a run chosen in the UI, so
// simulation_run_id is supplied by the caller and is intentionally NOT a
// column here. base_station_id must reference an existing station.
export const TRAFFIC_LOG_IMPORT: ImportConfig = {
  entitySingular: 'traffic log',
  entityPlural: 'traffic logs',
  fields: [
    { key: 'base_station_id', type: 'string', required: true, example: '00000000-0000-0000-0000-000000000000', hint: 'existing base station UUID' },
    { key: 'time_step', type: 'integer', required: true, min: 0, example: 0 },
    { key: 'recorded_at', type: 'datetime', required: true, example: '2026-07-14T00:00:00Z', hint: 'ISO 8601' },
    { key: 'active_users', type: 'integer', required: false, min: 0, example: 120, hint: 'defaults to 0' },
    { key: 'prb_utilization_pct', type: 'number', required: true, min: 0, max: 100, example: 42.5, hint: '0-100' },
    { key: 'throughput_mbps', type: 'number', required: false, min: 0, example: 350, hint: 'defaults to 0' },
  ],
};

export const ENERGY_LOG_IMPORT: ImportConfig = {
  entitySingular: 'energy log',
  entityPlural: 'energy logs',
  fields: [
    { key: 'base_station_id', type: 'string', required: true, example: '00000000-0000-0000-0000-000000000000', hint: 'existing base station UUID' },
    { key: 'time_step', type: 'integer', required: true, min: 0, example: 0 },
    { key: 'recorded_at', type: 'datetime', required: true, example: '2026-07-14T00:00:00Z', hint: 'ISO 8601' },
    { key: 'power_watts', type: 'number', required: true, min: 0, example: 210.5 },
    { key: 'energy_kwh', type: 'number', required: true, min: 0, example: 0.0526 },
    { key: 'power_state', type: 'enum', required: true, enumValues: POWER_STATES, example: 'active_full' },
  ],
};

export const CARBON_LOG_IMPORT: ImportConfig = {
  entitySingular: 'carbon log',
  entityPlural: 'carbon logs',
  fields: [
    { key: 'base_station_id', type: 'string', required: true, example: '00000000-0000-0000-0000-000000000000', hint: 'existing base station UUID' },
    { key: 'time_step', type: 'integer', required: true, min: 0, example: 0 },
    { key: 'recorded_at', type: 'datetime', required: true, example: '2026-07-14T00:00:00Z', hint: 'ISO 8601' },
    { key: 'grid_carbon_intensity_gco2_kwh', type: 'number', required: true, min: 0, example: 174.2 },
    { key: 'co2_emitted_grams', type: 'number', required: true, min: 0, example: 9.15 },
    { key: 'energy_log_id', type: 'integer', required: false, min: 1, example: 1, hint: 'optional link to an energy log id' },
  ],
};
