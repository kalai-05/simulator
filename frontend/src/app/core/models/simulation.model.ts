export type SimulationStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';

export interface SimulationRun {
  id: string;
  name: string;
  created_by: string | null;
  ai_enabled: boolean;
  seed: number;
  step_size_minutes: number;
  horizon_hours: number;
  scenario_config: Record<string, unknown>;
  status: SimulationStatus;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface SimulationRunCreate {
  name: string;
  ai_enabled?: boolean;
  seed?: number;
  step_size_minutes?: number;
  horizon_hours?: number;
  scenario_config?: Record<string, unknown>;
}

export interface SimulationResult {
  id: string;
  simulation_run_id: string;
  total_energy_kwh: number;
  total_co2_kg: number;
  baseline_energy_kwh: number | null;
  energy_saving_pct: number | null;
  co2_saving_kg: number | null;
  avg_prb_utilization_pct: number | null;
  sla_violations: number;
  generated_at: string;
}

export interface SimulationResultUpsert {
  total_energy_kwh: number;
  total_co2_kg: number;
  baseline_energy_kwh?: number | null;
  energy_saving_pct?: number | null;
  co2_saving_kg?: number | null;
  avg_prb_utilization_pct?: number | null;
  sla_violations?: number;
}
