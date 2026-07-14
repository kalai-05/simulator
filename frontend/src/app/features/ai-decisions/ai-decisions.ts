import { PercentPipe, SlicePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import { ChartConfiguration } from 'chart.js';

import { AIDecision } from '../../core/models/ai-decision.model';
import { SimulationRun } from '../../core/models/simulation.model';
import { AiDecisionService } from '../../core/services/ai-decision.service';
import { SimulationService } from '../../core/services/simulation.service';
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

@Component({
  selector: 'app-ai-decisions',
  standalone: true,
  imports: [
    FormsModule,
    PercentPipe,
    SlicePipe,
    MatFormFieldModule,
    MatSelectModule,
    MatTableModule,
    MatProgressBarModule,
    ChartComponent,
    EmptyStateComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './ai-decisions.html',
  styleUrl: './ai-decisions.scss',
})
export class AiDecisionsComponent {
  private readonly simulationService = inject(SimulationService);
  private readonly aiDecisionService = inject(AiDecisionService);

  protected readonly runs = signal<SimulationRun[]>([]);
  protected readonly selectedRunId = signal<string | null>(null);
  protected readonly decisions = signal<AIDecision[]>([]);
  protected readonly loading = signal(false);

  protected readonly displayedColumns = ['time_step', 'base_station_id', 'recommended_action', 'confidence_score', 'reason'];

  protected readonly actionDistributionData = computed<ChartConfiguration['data']>(() => {
    const counts: Record<string, number> = {};
    for (const decision of this.decisions()) {
      counts[decision.recommended_action] = (counts[decision.recommended_action] ?? 0) + 1;
    }
    const labels = Object.keys(counts);
    return {
      labels,
      datasets: [
        {
          label: 'Decisions',
          data: Object.values(counts),
          backgroundColor: labels.map((label) => ACTION_COLORS[label] ?? '#9e9e9e'),
        },
      ],
    };
  });

  constructor() {
    this.simulationService.list().subscribe((page) => {
      this.runs.set(page.items);
      if (page.items.length > 0) {
        this.selectedRunId.set(page.items[0].id);
        this.loadDecisions(page.items[0].id);
      }
    });
  }

  protected onRunChange(runId: string): void {
    this.selectedRunId.set(runId);
    this.loadDecisions(runId);
  }

  private loadDecisions(runId: string): void {
    this.loading.set(true);
    this.aiDecisionService.listAll(runId).subscribe({
      next: (decisions) => {
        this.decisions.set(decisions);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }
}
