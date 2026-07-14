import { DatePipe, DecimalPipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal, viewChild } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { ChartConfiguration } from 'chart.js';

import { EnergySummary, CarbonSummary, ReportData } from '../../core/models/report.model';
import { SimulationResult, SimulationRun } from '../../core/models/simulation.model';
import { CarbonLog, EnergyLog } from '../../core/models/telemetry.model';
import { AiDecisionService } from '../../core/services/ai-decision.service';
import { NotificationService } from '../../core/services/notification.service';
import { ReportExportService } from '../../core/services/report-export.service';
import { SimulationService } from '../../core/services/simulation.service';
import { TelemetryService } from '../../core/services/telemetry.service';
import { ChartComponent } from '../../shared/charts/chart/chart';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state';

const ACTION_COLORS: Record<string, string> = {
  stay_active: '#1e88e5',
  reduce_power: '#8e24aa',
  micro_sleep: '#f9a825',
  deep_sleep: '#6d4c41',
  wake_up: '#1b8e3d',
  offload_traffic: '#c62828',
};

function sumByStep<T extends { time_step: number }>(
  records: T[],
  valueOf: (r: T) => number,
): { steps: number[]; values: number[] } {
  const totals = new Map<number, number>();
  for (const record of records) {
    totals.set(record.time_step, (totals.get(record.time_step) ?? 0) + valueOf(record));
  }
  const steps = [...totals.keys()].sort((a, b) => a - b);
  return { steps, values: steps.map((s) => totals.get(s) ?? 0) };
}

@Component({
  selector: 'app-reports',
  standalone: true,
  imports: [
    DatePipe,
    DecimalPipe,
    MatFormFieldModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatMenuModule,
    MatProgressBarModule,
    ChartComponent,
    EmptyStateComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './reports.html',
  styleUrl: './reports.scss',
})
export class ReportsComponent {
  private readonly simulationService = inject(SimulationService);
  private readonly telemetryService = inject(TelemetryService);
  private readonly aiDecisionService = inject(AiDecisionService);
  private readonly exportService = inject(ReportExportService);
  private readonly notification = inject(NotificationService);

  protected readonly runs = signal<SimulationRun[]>([]);
  protected readonly selectedRun = signal<SimulationRun | null>(null);
  protected readonly result = signal<SimulationResult | null>(null);
  protected readonly energyLogs = signal<EnergyLog[]>([]);
  protected readonly carbonLogs = signal<CarbonLog[]>([]);
  protected readonly aiDecisionCounts = signal<Record<string, number>>({});
  protected readonly loading = signal(false);
  protected readonly notFound = signal(false);
  protected readonly exporting = signal(false);

  private readonly energyChart = viewChild<ChartComponent>('energyChart');
  private readonly carbonChart = viewChild<ChartComponent>('carbonChart');
  private readonly aiDecisionsChart = viewChild<ChartComponent>('aiDecisionsChart');

  protected readonly hasTelemetry = computed(() => this.energyLogs().length > 0 || this.carbonLogs().length > 0);

  protected readonly energySummary = computed<EnergySummary>(() => {
    const logs = this.energyLogs();
    const breakdown: Record<string, number> = {};
    for (const log of logs) {
      breakdown[log.power_state] = (breakdown[log.power_state] ?? 0) + 1;
    }
    return {
      totalEnergyKwh: logs.reduce((sum, l) => sum + l.energy_kwh, 0),
      avgPowerWatts: logs.length ? logs.reduce((sum, l) => sum + l.power_watts, 0) / logs.length : 0,
      peakPowerWatts: logs.reduce((max, l) => Math.max(max, l.power_watts), 0),
      minPowerWatts: logs.length ? logs.reduce((min, l) => Math.min(min, l.power_watts), Infinity) : 0,
      readingCount: logs.length,
      powerStateBreakdown: breakdown,
    };
  });

  protected readonly carbonSummary = computed<CarbonSummary>(() => {
    const logs = this.carbonLogs();
    return {
      totalCo2Kg: logs.reduce((sum, l) => sum + l.co2_emitted_grams, 0) / 1000,
      avgIntensityGco2Kwh: logs.length
        ? logs.reduce((sum, l) => sum + l.grid_carbon_intensity_gco2_kwh, 0) / logs.length
        : 0,
      minIntensityGco2Kwh: logs.length
        ? logs.reduce((min, l) => Math.min(min, l.grid_carbon_intensity_gco2_kwh), Infinity)
        : 0,
      maxIntensityGco2Kwh: logs.reduce((max, l) => Math.max(max, l.grid_carbon_intensity_gco2_kwh), 0),
      readingCount: logs.length,
    };
  });

  protected readonly energyChartData = computed<ChartConfiguration['data']>(() => {
    const { steps, values } = sumByStep(this.energyLogs(), (l: EnergyLog) => l.power_watts);
    return {
      labels: steps.map(String),
      datasets: [
        {
          label: 'Fleet power draw (W)',
          data: values,
          borderColor: '#1e88e5',
          backgroundColor: 'rgba(30, 136, 229, 0.15)',
          fill: true,
          tension: 0.3,
          pointRadius: 0,
        },
      ],
    };
  });

  protected readonly carbonChartData = computed<ChartConfiguration['data']>(() => {
    const { steps, values } = sumByStep(this.carbonLogs(), (l: CarbonLog) => l.co2_emitted_grams);
    return {
      labels: steps.map(String),
      datasets: [{ label: 'CO2 emitted (g)', data: values, backgroundColor: 'rgba(27, 142, 61, 0.6)' }],
    };
  });

  protected readonly aiDecisionsChartData = computed<ChartConfiguration['data']>(() => {
    const counts = this.aiDecisionCounts();
    const labels = Object.keys(counts);
    return {
      labels,
      datasets: [
        { data: Object.values(counts), backgroundColor: labels.map((l) => ACTION_COLORS[l] ?? '#9e9e9e') },
      ],
    };
  });

  constructor() {
    this.simulationService.list(undefined, 0, 100).subscribe((page) => {
      this.runs.set(page.items);
    });
  }

  protected onRunChange(runId: string): void {
    const run = this.runs().find((r) => r.id === runId) ?? null;
    this.selectedRun.set(run);
    this.result.set(null);
    this.energyLogs.set([]);
    this.carbonLogs.set([]);
    this.aiDecisionCounts.set({});
    this.notFound.set(false);
    if (!run) {
      return;
    }

    this.loading.set(true);
    this.simulationService.getResults(run.id).subscribe({
      next: (result) => this.result.set(result),
      error: (error: HttpErrorResponse) => {
        if (error.status === 404) {
          this.notFound.set(true);
        }
      },
    });

    this.telemetryService.listAllEnergyLogs(run.id).subscribe((logs) => this.energyLogs.set(logs));
    this.telemetryService.listAllCarbonLogs(run.id).subscribe((logs) => this.carbonLogs.set(logs));
    this.aiDecisionService.listAll(run.id).subscribe({
      next: (decisions) => {
        const counts: Record<string, number> = {};
        for (const d of decisions) {
          counts[d.recommended_action] = (counts[d.recommended_action] ?? 0) + 1;
        }
        this.aiDecisionCounts.set(counts);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  protected print(): void {
    window.print();
  }

  protected exportCsv(): void {
    const data = this.buildReportData();
    if (!data) {
      return;
    }
    this.exportService.exportCsv(data);
    this.notification.success('CSV report downloaded.');
  }

  protected async exportExcel(): Promise<void> {
    const data = this.buildReportData();
    if (!data) {
      return;
    }
    this.exporting.set(true);
    try {
      await this.exportService.exportExcel(data);
      this.notification.success('Excel report downloaded.');
    } finally {
      this.exporting.set(false);
    }
  }

  protected async exportPdf(): Promise<void> {
    const data = this.buildReportData();
    if (!data) {
      return;
    }
    this.exporting.set(true);
    try {
      await this.exportService.exportPdf(data, {
        energyChart: this.energyChart()?.toBase64Image() ?? null,
        carbonChart: this.carbonChart()?.toBase64Image() ?? null,
        aiDecisionsChart: this.aiDecisionsChart()?.toBase64Image() ?? null,
      });
      this.notification.success('PDF report downloaded.');
    } finally {
      this.exporting.set(false);
    }
  }

  private buildReportData(): ReportData | null {
    const run = this.selectedRun();
    if (!run) {
      this.notification.error('Select a simulation run first.');
      return null;
    }
    return {
      run,
      result: this.result(),
      energyLogs: this.energyLogs(),
      carbonLogs: this.carbonLogs(),
      energySummary: this.energySummary(),
      carbonSummary: this.carbonSummary(),
      generatedAt: new Date(),
    };
  }
}
