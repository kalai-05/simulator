export type PowerState = 'active_full' | 'active_low_power' | 'micro_sleep' | 'deep_sleep' | 'off';

export interface TrafficLog {
  id: number;
  simulation_run_id: string;
  base_station_id: string;
  time_step: number;
  recorded_at: string;
  active_users: number;
  prb_utilization_pct: number;
  throughput_mbps: number;
}

export interface EnergyLog {
  id: number;
  simulation_run_id: string;
  base_station_id: string;
  time_step: number;
  recorded_at: string;
  power_watts: number;
  energy_kwh: number;
  power_state: PowerState;
}

export interface CarbonLog {
  id: number;
  simulation_run_id: string;
  base_station_id: string;
  energy_log_id: number | null;
  time_step: number;
  recorded_at: string;
  grid_carbon_intensity_gco2_kwh: number;
  co2_emitted_grams: number;
}
