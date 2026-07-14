export type AIAction =
  | 'stay_active'
  | 'reduce_power'
  | 'micro_sleep'
  | 'deep_sleep'
  | 'wake_up'
  | 'offload_traffic';

export interface AIDecision {
  id: number;
  simulation_run_id: string;
  base_station_id: string;
  time_step: number;
  recorded_at: string;
  model_name: string;
  model_version: string;
  recommended_action: AIAction;
  confidence_score: number;
  predicted_load_pct: number | null;
  expected_energy_saving_kwh: number | null;
  applied: boolean;
  reason: string | null;
}
