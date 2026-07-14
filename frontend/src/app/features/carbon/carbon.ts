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
  selector: 'app-carbon',
  standalone: true,
  imports: [DecimalPipe, MatFormFieldModule, MatSelectModule, MatProgressBarModule, ChartComponent, EmptyStateComponent, KpiCardComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './carbon.html',
  styleUrl: './carbon.scss',
})
export class CarbonComponent {
  private readonly simulationService = inject(SimulationService);
  private readonly telemetryService = inject(TelemetryService);

  protected readonly runs = signal<SimulationRun[]>([]);
  protected readonly selectedRunId = signal<string | null>(null);
  protected readonly loading = signal(false);

  // Server-computed rollups instead of fetching every carbon row and
  // reducing in the browser.
  protected readonly summary = signal<TelemetrySummary | null>(null);
  protected readonly series = signal<TelemetrySeries | null>(null);

  protected readonly readingCount = computed(() => this.summary()?.carbon_reading_count ?? 0);
  protected readonly totalCo2Kg = computed(() => this.summary()?.total_co2_kg ?? 0);
  protected readonly avgIntensity = computed(() => this.summary()?.avg_intensity_gco2_kwh ?? 0);

  // Fleet-wide CO2 emitted per time step (bars) against the grid carbon
  // intensity used at that step (line) -- shows visually how emissions
  // track the diurnal grid-mix curve, not just raw energy volume.
  protected readonly emissionsOverTimeData = computed<ChartConfiguration['data']>(() => {
    const series = this.series();
    const steps = series?.steps ?? [];
    return {
      labels: steps.map((s) => `${s}`),
      datasets: [
        {
          type: 'bar' as const,
          label: 'CO2 emitted (g)',
          data: series?.co2_grams ?? [],
          backgroundColor: 'rgba(27, 142, 61, 0.5)',
          yAxisID: 'y',
        },
        {
          type: 'line' as const,
          label: 'Grid intensity (gCO2/kWh)',
          data: series?.grid_intensity ?? [],
          borderColor: '#f9a825',
          pointRadius: 0,
          yAxisID: 'y1',
        },
      ],
    };
  });

  protected readonly emissionsOverTimeOptions: ChartConfiguration['options'] = {
    scales: {
      y: { position: 'left', title: { display: true, text: 'CO2 (g)' } },
      y1: { position: 'right', title: { display: true, text: 'gCO2/kWh' }, grid: { drawOnChartArea: false } },
    },
  };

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
