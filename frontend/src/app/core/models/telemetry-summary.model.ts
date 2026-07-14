/** Mirrors backend app/schemas/telemetry_summary.py — server-computed rollups
 * so the dashboards never fetch raw telemetry rows just to aggregate them. */
export interface TelemetrySummary {
  total_energy_kwh: number;
  avg_power_watts: number;
  peak_power_watts: number;
  min_power_watts: number;
  energy_reading_count: number;
  power_state_breakdown: Record<string, number>;

  total_co2_kg: number;
  avg_intensity_gco2_kwh: number;
  min_intensity_gco2_kwh: number;
  max_intensity_gco2_kwh: number;
  carbon_reading_count: number;

  latest_step: number | null;
  active_towers: number;
  sleeping_towers: number;
  current_users: number;
  current_power_watts: number;

  ai_action_counts: Record<string, number>;
}

/** Per-step fleet aggregates for the time-series charts; every array is
 * aligned to `steps`. */
export interface TelemetrySeries {
  steps: number[];
  traffic_users: number[];
  power_watts: number[];
  co2_grams: number[];
  grid_intensity: number[];
}
