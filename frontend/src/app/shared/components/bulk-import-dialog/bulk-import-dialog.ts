import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Observable } from 'rxjs';

import { BulkImportResult, ImportConfig, PreviewRow } from '../../../core/models/bulk-import.model';
import { BulkImportParserService } from '../../../core/services/bulk-import-parser.service';
import { NotificationService } from '../../../core/services/notification.service';

export interface BulkImportDialogData {
  title: string;
  config: ImportConfig;
  submit: (records: Record<string, unknown>[]) => Observable<BulkImportResult>;
}

type DialogState = 'upload' | 'preview' | 'importing' | 'result';

// Cap how many rows are rendered in the preview table; validation still runs
// over every row and the full valid set is imported — this only bounds DOM size.
const MAX_PREVIEW_ROWS = 500;

@Component({
  selector: 'app-bulk-import-dialog',
  standalone: true,
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatMenuModule,
    MatProgressBarModule,
    MatTableModule,
    MatTooltipModule,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './bulk-import-dialog.html',
  styleUrl: './bulk-import-dialog.scss',
})
export class BulkImportDialogComponent {
  protected readonly data = inject<BulkImportDialogData>(MAT_DIALOG_DATA);
  private readonly dialogRef = inject(MatDialogRef<BulkImportDialogComponent>);
  private readonly parser = inject(BulkImportParserService);
  private readonly notification = inject(NotificationService);

  protected readonly state = signal<DialogState>('upload');
  protected readonly fileName = signal<string | null>(null);
  protected readonly parseError = signal<string | null>(null);
  protected readonly previewRows = signal<PreviewRow[]>([]);
  protected readonly result = signal<BulkImportResult | null>(null);
  protected readonly dragOver = signal(false);

  protected readonly validRows = computed(() => this.previewRows().filter((r) => r.errors.length === 0));
  protected readonly invalidCount = computed(() => this.previewRows().length - this.validRows().length);
  protected readonly displayRows = computed(() => this.previewRows().slice(0, MAX_PREVIEW_ROWS));
  protected readonly hiddenRowCount = computed(() => Math.max(0, this.previewRows().length - MAX_PREVIEW_ROWS));

  protected readonly columnKeys = this.data.config.fields.map((f) => f.key);
  protected readonly tableColumns = ['__row', ...this.columnKeys, '__status'];

  // --- File intake ----------------------------------------------------------

  protected onFilePicked(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (file) {
      void this.handleFile(file);
    }
    input.value = ''; // allow re-picking the same file
  }

  protected onDragOver(event: DragEvent): void {
    event.preventDefault();
    this.dragOver.set(true);
  }

  protected onDragLeave(event: DragEvent): void {
    event.preventDefault();
    this.dragOver.set(false);
  }

  protected onDrop(event: DragEvent): void {
    event.preventDefault();
    this.dragOver.set(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      void this.handleFile(file);
    }
  }

  private async handleFile(file: File): Promise<void> {
    this.fileName.set(file.name);
    this.parseError.set(null);
    try {
      const rawRows = await this.parser.parse(file);
      if (rawRows.length === 0) {
        this.parseError.set('No data rows found in the file.');
        return;
      }
      this.previewRows.set(this.parser.buildPreview(rawRows, this.data.config));
      this.state.set('preview');
    } catch (err) {
      this.parseError.set(err instanceof Error ? err.message : 'Could not read the file.');
    }
  }

  // --- Templates ------------------------------------------------------------

  protected downloadCsvTemplate(): void {
    const csv = this.parser.buildCsvTemplate(this.data.config);
    downloadBlob(new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8' }), this.templateName('csv'));
  }

  protected async downloadExcelTemplate(): Promise<void> {
    const blob = await this.parser.buildExcelTemplate(this.data.config);
    downloadBlob(blob, this.templateName('xlsx'));
  }

  private templateName(ext: string): string {
    return `${this.data.config.entityPlural.replace(/\s+/g, '-')}-import-template.${ext}`;
  }

  // --- Import ---------------------------------------------------------------

  protected runImport(): void {
    const records = this.validRows().map((r) => r.record);
    if (records.length === 0) {
      return;
    }
    this.state.set('importing');
    this.data.submit(records).subscribe({
      next: (result) => {
        this.result.set(result);
        this.state.set('result');
      },
      error: () => {
        // The HTTP error interceptor already surfaces a toast; just let the
        // user retry from the preview rather than stranding them on a spinner.
        this.notification.error('Import request failed. Please try again.');
        this.state.set('preview');
      },
    });
  }

  protected reset(): void {
    this.fileName.set(null);
    this.parseError.set(null);
    this.previewRows.set([]);
    this.result.set(null);
    this.state.set('upload');
  }

  protected done(): void {
    // Return the result so the host page can refresh its list + toast a summary.
    this.dialogRef.close(this.result());
  }

  protected cellValue(row: PreviewRow, key: string): string {
    const value = row.raw[key];
    return value === undefined || value === null ? '' : String(value);
  }
}

function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
