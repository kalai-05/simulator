import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { forkJoin } from 'rxjs';
import { ChartConfiguration } from 'chart.js';

import { BaseStation } from '../../core/models/base-station.model';
import { SimulationResult, SimulationRun } from '../../core/models/simulation.model';
import { TelemetrySeries, TelemetrySummary } from '../../core/models/telemetry-summary.model';
import { BaseStationService } from '../../core/services/base-station.service';
import { SimulationService } from '../../core/services/simulation.service';
import { TelemetryService } from '../../core/services/telemetry.service';
import { ChartComponent } from '../../shared/charts/chart/chart';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state';
import { KpiCardComponent } from '../../shared/components/kpi-card/kpi-card';

const ACTION_COLORS: Record<string, string> = {
  stay_active: '#1e88e5',
  reduce_power: '#8e24aa',
  micro_sleep: '#f9a825',
  deep_sleep: '#6d4c41',
  wake_up: '#1b8e3d',
  offload_traffic: '#c62828',
};

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [
    DecimalPipe,
    MatFormFieldModule,
    MatSelectModule,
    MatProgressBarModule,
    KpiCardComponent,
    ChartComponent,
    EmptyStateComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.scss',
})
export class DashboardComponent {
  private readonly stationService = inject(BaseStationService);
  private readonly simulationService = inject(SimulationService);
  private readonly telemetryService = inject(TelemetryService);

  protected readonly stations = signal<BaseStation[]>([]);
  protected readonly runs = signal<SimulationRun[]>([]);
  protected readonly selectedRunId = signal<string | null>(null);
  protected readonly loadingRunData = signal(false);

  // The dashboard now reads two small server-side rollups (summary + series)
  // instead of pulling every traffic/energy/carbon/AI row and aggregating in
  // the browser — a handful of numbers rather than tens of thousands of rows.
  protected readonly summary = signal<TelemetrySummary | null>(null);
  protected readonly series = signal<TelemetrySeries | null>(null);
  protected readonly result = signal<SimulationResult | null>(null);

  protected readonly hasRunData = computed(() => {
    const summary = this.summary();
    return summary !== null && (summary.energy_reading_count > 0 || summary.carbon_reading_count > 0);
  });

  // --- Cards ---------------------------------------------------------------

  protected readonly totalTowers = computed(() => this.stations().length);
  protected readonly activeTowers = computed(() => this.summary()?.active_towers ?? 0);
  protected readonly sleepingTowers = computed(() => this.summary()?.sleeping_towers ?? 0);
  protected readonly currentUsers = computed(() => this.summary()?.current_users ?? 0);
  protected readonly currentEnergyWatts = computed(() => this.summary()?.current_power_watts ?? 0);
  protected readonly totalCarbonKg = computed(() => this.summary()?.total_co2_kg ?? 0);
  protected readonly powerSavingPct = computed(() => this.result()?.energy_saving_pct ?? null);

  // --- Charts ----------------------------------------------------------------

  protected readonly trafficChartData = computed<ChartConfiguration['data']>(() => {
    const series = this.series();
    return {
      labels: (series?.steps ?? []).map(String),
      datasets: [
        {
          label: 'Active users (fleet)',
          data: series?.traffic_users ?? [],
          borderColor: '#8e24aa',
          backgroundColor: 'rgba(142, 36, 170, 0.15)',
          fill: true,
          tension: 0.3,
          pointRadius: 0,
        },
      ],
    };
  });

  protected readonly energyChartData = computed<ChartConfiguration['data']>(() => {
    const series = this.series();
    return {
      labels: (series?.steps ?? []).map(String),
      datasets: [
        {
          label: 'Fleet power draw (W)',
          data: series?.power_watts ?? [],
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
    const series = this.series();
    return {
      labels: (series?.steps ?? []).map(String),
      datasets: [
        {
          label: 'CO2 emitted (g)',
          data: series?.co2_grams ?? [],
          backgroundColor: 'rgba(27, 142, 61, 0.6)',
        },
      ],
    };
  });

  protected readonly aiDecisionCount = computed(() =>
    Object.values(this.summary()?.ai_action_counts ?? {}).reduce((sum, n) => sum + n, 0),
  );

  protected readonly aiDecisionsChartData = computed<ChartConfiguration['data']>(() => {
    const counts = this.summary()?.ai_action_counts ?? {};
    const labels = Object.keys(counts);
    return {
      labels,
      datasets: [
        {
          data: Object.values(counts),
          backgroundColor: labels.map((label) => ACTION_COLORS[label] ?? '#9e9e9e'),
        },
      ],
    };
  });

  constructor() {
    this.stationService.list({ limit: 100 }).subscribe((page) => this.stations.set(page.items));
    this.simulationService.list(undefined, 0, 50).subscribe((page) => {
      this.runs.set(page.items);
      if (page.items.length > 0) {
        this.selectedRunId.set(page.items[0].id);
        this.loadRunData(page.items[0].id);
      }
    });
  }

  protected onRunChange(runId: string): void {
    this.selectedRunId.set(runId);
    this.loadRunData(runId);
  }

  private loadRunData(runId: string): void {
    this.loadingRunData.set(true);
    this.summary.set(null);
    this.series.set(null);
    this.result.set(null);

    this.simulationService.getResults(runId).subscribe({
      next: (result) => this.result.set(result),
      // 404 just means "no results yet" -- powerSavingPct() renders that as
      // "--"; any other status is surfaced globally by the error interceptor.
      error: () => {},
    });

    // Two small aggregation calls resolved together, so loading only clears
    // once both the KPI cards and the charts have their data.
    forkJoin({
      summary: this.telemetryService.getSummary(runId),
      series: this.telemetryService.getSeries(runId),
    }).subscribe({
      next: ({ summary, series }) => {
        this.summary.set(summary);
        this.series.set(series);
        this.loadingRunData.set(false);
      },
      error: () => this.loadingRunData.set(false),
    });
  }
}
