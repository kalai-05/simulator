import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';

import { BaseStation, StationTechnology, StationType } from '../../../core/models/base-station.model';

export interface BaseStationDialogData {
  station: BaseStation | null;
}

const STATION_TYPES: StationType[] = ['macro', 'micro', 'pico', 'femto'];
const TECHNOLOGIES: StationTechnology[] = ['4G', '5G', '6G'];

@Component({
  selector: 'app-base-station-dialog',
  standalone: true,
  imports: [ReactiveFormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatSelectModule, MatButtonModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './base-station-dialog.html',
})
export class BaseStationDialogComponent {
  private readonly fb = inject(FormBuilder);
  protected readonly dialogRef = inject(MatDialogRef<BaseStationDialogComponent>);
  protected readonly data = inject<BaseStationDialogData>(MAT_DIALOG_DATA);

  protected readonly stationTypes = STATION_TYPES;
  protected readonly technologies = TECHNOLOGIES;
  protected readonly isEdit = this.data.station !== null;

  protected readonly form = this.fb.nonNullable.group({
    name: [this.data.station?.name ?? '', [Validators.required, Validators.maxLength(150)]],
    station_type: [this.data.station?.station_type ?? ('macro' as StationType), Validators.required],
    technology: [this.data.station?.technology ?? ('6G' as StationTechnology), Validators.required],
    latitude: [this.data.station?.latitude ?? 0, [Validators.required, Validators.min(-90), Validators.max(90)]],
    longitude: [this.data.station?.longitude ?? 0, [Validators.required, Validators.min(-180), Validators.max(180)]],
    max_tx_power_w: [this.data.station?.max_tx_power_w ?? 40, [Validators.required, Validators.min(0.01)]],
    min_tx_power_w: [this.data.station?.min_tx_power_w ?? 5, [Validators.required, Validators.min(0)]],
    coverage_radius_m: [this.data.station?.coverage_radius_m ?? 500, [Validators.required, Validators.min(1)]],
    region: [this.data.station?.region ?? ''],
  });

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const value = this.form.getRawValue();
    this.dialogRef.close({ ...value, region: value.region || null });
  }
}
