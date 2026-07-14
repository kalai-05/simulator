import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { ChartConfiguration } from 'chart.js';

import { SimulationRun } from '../../core/models/simulation.model';
import { TelemetrySeries, TelemetrySummary } from '../../core/models/telemetry-summary.model';
import { SimulationService } from '../../core/services/simulation.service';
import { TelemetryService } from '../../core/services/telemetry.service';
import { ChartComponent } from '../../shared/charts/chart/chart';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state';
import { KpiCardComponent } from '../../shared/components/kpi-card/kpi-card';

@Component({
  selector: 'app-energy',
  standalone: true,
  imports: [DecimalPipe, MatFormFieldModule, MatSelectModule, MatProgressBarModule, ChartComponent, EmptyStateComponent, KpiCardComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './energy.html',
  styleUrl: './energy.scss',
})
export class EnergyComponent {
  private readonly simulationService = inject(SimulationService);
  private readonly telemetryService = inject(TelemetryService);

  protected readonly runs = signal<SimulationRun[]>([]);
  protected readonly selectedRunId = signal<string | null>(null);
  protected readonly loading = signal(false);

  // Server-computed rollups instead of fetching every energy row and
  // reducing in the browser.
  protected readonly summary = signal<TelemetrySummary | null>(null);
  protected readonly series = signal<TelemetrySeries | null>(null);

  protected readonly readingCount = computed(() => this.summary()?.energy_reading_count ?? 0);
  protected readonly totalEnergyKwh = computed(() => this.summary()?.total_energy_kwh ?? 0);
  protected readonly avgPowerWatts = computed(() => this.summary()?.avg_power_watts ?? 0);
  protected readonly peakPowerWatts = computed(() => this.summary()?.peak_power_watts ?? 0);

  protected readonly powerOverTimeData = computed<ChartConfiguration['data']>(() => {
    const series = this.series();
    return {
      labels: (series?.steps ?? []).map((s) => `${s}`),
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

  constructor() {
    this.simulationService.list().subscribe((page) => {
      this.runs.set(page.items);
      if (page.items.length > 0) {
        this.selectedRunId.set(page.items[0].id);
        this.loadData(page.items[0].id);
      }
    });
  }

  protected onRunChange(runId: string): void {
    this.selectedRunId.set(runId);
    this.loadData(runId);
  }

  private loadData(runId: string): void {
    this.loading.set(true);
    this.summary.set(null);
    this.series.set(null);
    this.telemetryService.getSummary(runId).subscribe({
      next: (summary) => this.summary.set(summary),
      error: () => this.loading.set(false),
    });
    this.telemetryService.getSeries(runId).subscribe({
      next: (series) => {
        this.series.set(series);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }
}
