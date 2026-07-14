import { NgClass } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';

import { BaseStation, StationStatus, StationType } from '../../core/models/base-station.model';
import { BASE_STATION_IMPORT } from '../../core/models/import-configs';
import { AuthService } from '../../core/services/auth.service';
import { BaseStationService } from '../../core/services/base-station.service';
import { NotificationService } from '../../core/services/notification.service';
import {
  BulkImportDialogComponent,
  BulkImportDialogData,
} from '../../shared/components/bulk-import-dialog/bulk-import-dialog';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '../../shared/components/confirm-dialog/confirm-dialog';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state';
import { BaseStationDialogComponent, BaseStationDialogData } from './base-station-dialog/base-station-dialog';

const STATUS_OPTIONS: StationStatus[] = ['active', 'sleep', 'off', 'maintenance'];
const TYPE_OPTIONS: StationType[] = ['macro', 'micro', 'pico', 'femto'];

@Component({
  selector: 'app-base-stations',
  standalone: true,
  imports: [
    NgClass,
    FormsModule,
    MatButtonModule,
    MatIconModule,
    MatTableModule,
    MatChipsModule,
    MatFormFieldModule,
    MatSelectModule,
    MatProgressBarModule,
    MatTooltipModule,
    MatDialogModule,
    EmptyStateComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './base-stations.html',
  styleUrl: './base-stations.scss',
})
export class BaseStationsComponent {
  protected readonly stationService = inject(BaseStationService);
  private readonly auth = inject(AuthService);
  private readonly dialog = inject(MatDialog);
  private readonly notification = inject(NotificationService);

  protected readonly statusOptions = STATUS_OPTIONS;
  protected readonly typeOptions = TYPE_OPTIONS;
  protected readonly statusFilter = signal<StationStatus | ''>('');
  protected readonly typeFilter = signal<StationType | ''>('');

  protected readonly displayedColumns = ['name', 'station_type', 'technology', 'status', 'region', 'coordinates', 'actions'];

  constructor() {
    this.refresh();
  }

  protected canManage(): boolean {
    return this.auth.hasRole('admin', 'researcher');
  }

  protected canDelete(): boolean {
    return this.auth.hasRole('admin');
  }

  protected refresh(): void {
    this.stationService
      .list({
        status: this.statusFilter() || undefined,
        station_type: this.typeFilter() || undefined,
        limit: 100,
      })
      .subscribe();
  }

  protected openCreateDialog(): void {
    const ref = this.dialog.open<BaseStationDialogComponent, BaseStationDialogData>(BaseStationDialogComponent, {
      width: '560px',
      data: { station: null },
    });

    ref.afterClosed().subscribe((result) => {
      if (!result) {
        return;
      }
      this.stationService.create(result).subscribe({
        next: () => this.notification.success('Base station created.'),
        error: () => {},
      });
    });
  }

  protected openImportDialog(): void {
    const ref = this.dialog.open<BulkImportDialogComponent, BulkImportDialogData>(BulkImportDialogComponent, {
      width: '840px',
      maxWidth: '95vw',
      data: {
        title: 'Import base stations',
        config: BASE_STATION_IMPORT,
        submit: (records) => this.stationService.bulkImport(records),
      },
    });

    ref.afterClosed().subscribe((result) => {
      if (result && result.created > 0) {
        this.notification.success(`Imported ${result.created} base station(s).`);
        this.refresh();
      }
    });
  }

  protected openEditDialog(station: BaseStation): void {
    const ref = this.dialog.open<BaseStationDialogComponent, BaseStationDialogData>(BaseStationDialogComponent, {
      width: '560px',
      data: { station },
    });

    ref.afterClosed().subscribe((result) => {
      if (!result) {
        return;
      }
      this.stationService.update(station.id, result).subscribe({
        next: () => this.notification.success('Base station updated.'),
        error: () => {},
      });
    });
  }

  protected confirmDelete(station: BaseStation): void {
    const ref = this.dialog.open<ConfirmDialogComponent, ConfirmDialogData, boolean>(ConfirmDialogComponent, {
      width: '420px',
      data: {
        title: 'Delete base station?',
        message: `"${station.name}" will be deactivated. Historical simulation data referencing it is preserved.`,
        confirmLabel: 'Delete',
        destructive: true,
      },
    });

    ref.afterClosed().subscribe((confirmed) => {
      if (!confirmed) {
        return;
      }
      this.stationService.remove(station.id).subscribe({
        next: () => this.notification.success('Base station deleted.'),
        error: () => {},
      });
    });
  }

  protected statusColor(status: StationStatus): string {
    switch (status) {
      case 'active':
        return 'status-chip--active';
      case 'sleep':
        return 'status-chip--sleep';
      case 'off':
        return 'status-chip--off';
      default:
        return 'status-chip--maintenance';
    }
  }
}
