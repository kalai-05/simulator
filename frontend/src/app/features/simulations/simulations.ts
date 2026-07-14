import { DatePipe, NgClass } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';

import { ImportConfig } from '../../core/models/bulk-import.model';
import {
  CARBON_LOG_IMPORT,
  ENERGY_LOG_IMPORT,
  SIMULATION_RUN_IMPORT,
  TRAFFIC_LOG_IMPORT,
} from '../../core/models/import-configs';
import { SimulationResult, SimulationRun } from '../../core/models/simulation.model';
import { AuthService } from '../../core/services/auth.service';
import { NotificationService } from '../../core/services/notification.service';
import { SimulationService } from '../../core/services/simulation.service';
import { LogKind, TelemetryService } from '../../core/services/telemetry.service';
import {
  BulkImportDialogComponent,
  BulkImportDialogData,
} from '../../shared/components/bulk-import-dialog/bulk-import-dialog';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '../../shared/components/confirm-dialog/confirm-dialog';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state';
import { KpiCardComponent } from '../../shared/components/kpi-card/kpi-card';
import { SimulationDialogComponent } from './simulation-dialog/simulation-dialog';

@Component({
  selector: 'app-simulations',
  standalone: true,
  imports: [
    DatePipe,
    NgClass,
    MatButtonModule,
    MatIconModule,
    MatTableModule,
    MatChipsModule,
    MatMenuModule,
    MatProgressBarModule,
    MatTooltipModule,
    MatDialogModule,
    EmptyStateComponent,
    KpiCardComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './simulations.html',
  styleUrl: './simulations.scss',
})
export class SimulationsComponent {
  protected readonly simulationService = inject(SimulationService);
  private readonly telemetryService = inject(TelemetryService);
  private readonly auth = inject(AuthService);
  private readonly dialog = inject(MatDialog);
  private readonly notification = inject(NotificationService);

  protected readonly displayedColumns = ['name', 'status', 'mode', 'horizon', 'created_at', 'actions'];
  protected readonly selectedRun = signal<SimulationRun | null>(null);
  protected readonly selectedResult = signal<SimulationResult | null>(null);
  protected readonly resultsLoading = signal(false);
  protected readonly resultsNotFound = signal(false);

  constructor() {
    this.simulationService.list().subscribe();
  }

  protected canManage(): boolean {
    return this.auth.hasRole('admin', 'researcher');
  }

  protected canDelete(): boolean {
    return this.auth.hasRole('admin');
  }

  protected openCreateDialog(): void {
    const ref = this.dialog.open(SimulationDialogComponent, { width: '520px' });
    ref.afterClosed().subscribe((result) => {
      if (!result) {
        return;
      }
      this.simulationService.create(result).subscribe({
        next: () => this.notification.success('Simulation run created.'),
        error: () => {},
      });
    });
  }

  protected openImportRunsDialog(): void {
    const ref = this.dialog.open<BulkImportDialogComponent, BulkImportDialogData>(BulkImportDialogComponent, {
      width: '840px',
      maxWidth: '95vw',
      data: {
        title: 'Import simulation runs',
        config: SIMULATION_RUN_IMPORT,
        submit: (records) => this.simulationService.bulkImport(records),
      },
    });

    ref.afterClosed().subscribe((result) => {
      if (result && result.created > 0) {
        this.notification.success(`Imported ${result.created} simulation run(s).`);
        this.simulationService.list().subscribe();
      }
    });
  }

  protected importTelemetry(run: SimulationRun, kind: LogKind): void {
    const config: ImportConfig =
      kind === 'traffic-logs'
        ? TRAFFIC_LOG_IMPORT
        : kind === 'energy-logs'
          ? ENERGY_LOG_IMPORT
          : CARBON_LOG_IMPORT;

    const ref = this.dialog.open<BulkImportDialogComponent, BulkImportDialogData>(BulkImportDialogComponent, {
      width: '840px',
      maxWidth: '95vw',
      data: {
        title: `Import ${config.entityPlural} — ${run.name}`,
        config,
        submit: (records) => this.telemetryService.bulkImport(run.id, kind, records),
      },
    });

    ref.afterClosed().subscribe((result) => {
      if (result && result.created > 0) {
        this.notification.success(`Imported ${result.created} ${config.entityPlural} into "${run.name}".`);
      }
    });
  }

  protected start(run: SimulationRun): void {
    this.simulationService.start(run.id).subscribe({
      next: () => this.notification.success(`"${run.name}" started.`),
      error: () => {},
    });
  }

  protected stop(run: SimulationRun): void {
    this.simulationService.stop(run.id).subscribe({
      next: () => this.notification.success(`"${run.name}" stopped.`),
      error: () => {},
    });
  }

  protected confirmDelete(run: SimulationRun): void {
    const ref = this.dialog.open<ConfirmDialogComponent, ConfirmDialogData, boolean>(ConfirmDialogComponent, {
      width: '420px',
      data: {
        title: 'Delete simulation run?',
        message: `"${run.name}" and all of its logged telemetry/AI decisions will be permanently removed.`,
        confirmLabel: 'Delete',
        destructive: true,
      },
    });

    ref.afterClosed().subscribe((confirmed) => {
      if (!confirmed) {
        return;
      }
      this.simulationService.remove(run.id).subscribe({
        next: () => {
          this.notification.success('Simulation run deleted.');
          if (this.selectedRun()?.id === run.id) {
            this.selectedRun.set(null);
            this.selectedResult.set(null);
          }
        },
        error: () => {},
      });
    });
  }

  protected selectRun(run: SimulationRun): void {
    this.selectedRun.set(run);
    this.selectedResult.set(null);
    this.resultsNotFound.set(false);
    this.resultsLoading.set(true);

    this.simulationService.getResults(run.id).subscribe({
      next: (result) => {
        this.selectedResult.set(result);
        this.resultsLoading.set(false);
      },
      error: (error: HttpErrorResponse) => {
        this.resultsLoading.set(false);
        if (error.status === 404) {
          this.resultsNotFound.set(true);
        }
      },
    });
  }

  protected statusColor(status: SimulationRun['status']): string {
    switch (status) {
      case 'completed':
        return 'status-chip--active';
      case 'running':
        return 'status-chip--sleep';
      case 'failed':
      case 'cancelled':
        return 'status-chip--off';
      default:
        return 'status-chip--maintenance';
    }
  }
}
