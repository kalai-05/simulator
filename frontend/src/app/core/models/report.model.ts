import { EnergyLog, CarbonLog } from './telemetry.model';
import { SimulationResult, SimulationRun } from './simulation.model';

export interface EnergySummary {
  totalEnergyKwh: number;
  avgPowerWatts: number;
  peakPowerWatts: number;
  minPowerWatts: number;
  readingCount: number;
  /** Count of readings at each power_state, e.g. { active_full: 40, deep_sleep: 12 } */
  powerStateBreakdown: Record<string, number>;
}

export interface CarbonSummary {
  totalCo2Kg: number;
  avgIntensityGco2Kwh: number;
  minIntensityGco2Kwh: number;
  maxIntensityGco2Kwh: number;
  readingCount: number;
}

/** Everything ReportExportService needs to render one run's report in any
 * of the three export formats — assembled once by ReportsComponent so the
 * export methods themselves stay free of HTTP/state concerns. */
export interface ReportData {
  run: SimulationRun;
  result: SimulationResult | null;
  energyLogs: EnergyLog[];
  carbonLogs: CarbonLog[];
  energySummary: EnergySummary;
  carbonSummary: CarbonSummary;
  generatedAt: Date;
}

/** Base64 PNG snapshots of the on-screen charts, captured via
 * ChartComponent.toBase64Image() — only needed for the PDF export, which is
 * the only format that embeds images rather than raw numbers. */
export interface ReportChartImages {
  energyChart: string | null;
  carbonChart: string | null;
  aiDecisionsChart: string | null;
}
