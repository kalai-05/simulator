import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

import { environment } from '../../../environments/environment';
import { BulkImportResult } from '../models/bulk-import.model';
import { PaginatedResponse } from '../models/pagination.model';
import {
  SimulationResult,
  SimulationResultUpsert,
  SimulationRun,
  SimulationRunCreate,
  SimulationStatus,
} from '../models/simulation.model';

@Injectable({ providedIn: 'root' })
export class SimulationService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiBaseUrl}/simulations`;

  private readonly _runs = signal<SimulationRun[]>([]);
  private readonly _total = signal(0);
  private readonly _loading = signal(false);

  readonly runs = this._runs.asReadonly();
  readonly total = this._total.asReadonly();
  readonly loading = this._loading.asReadonly();

  list(status?: SimulationStatus, offset = 0, limit = 50): Observable<PaginatedResponse<SimulationRun>> {
    this._loading.set(true);
    let params = new HttpParams().set('offset', offset).set('limit', limit);
    if (status) {
      params = params.set('status', status);
    }

    return this.http.get<PaginatedResponse<SimulationRun>>(this.baseUrl, { params }).pipe(
      tap((page) => {
        this._runs.set(page.items);
        this._total.set(page.total);
        this._loading.set(false);
      }),
    );
  }

  get(id: string): Observable<SimulationRun> {
    return this.http.get<SimulationRun>(`${this.baseUrl}/${id}`);
  }

  /** Bulk import of run definitions; caller refreshes the list afterwards. */
  bulkImport(records: Record<string, unknown>[]): Observable<BulkImportResult> {
    return this.http.post<BulkImportResult>(`${this.baseUrl}/bulk`, records);
  }

  create(payload: SimulationRunCreate): Observable<SimulationRun> {
    return this.http.post<SimulationRun>(this.baseUrl, payload).pipe(
      tap((run) => {
        this._runs.update((list) => [run, ...list]);
        this._total.update((total) => total + 1);
      }),
    );
  }

  start(id: string): Observable<SimulationRun> {
    return this.http
      .post<SimulationRun>(`${this.baseUrl}/${id}/start`, {})
      .pipe(tap((updated) => this.replaceInList(updated)));
  }

  stop(id: string): Observable<SimulationRun> {
    return this.http
      .post<SimulationRun>(`${this.baseUrl}/${id}/stop`, {})
      .pipe(tap((updated) => this.replaceInList(updated)));
  }

  remove(id: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/${id}`).pipe(
      tap(() => {
        this._runs.update((list) => list.filter((r) => r.id !== id));
        this._total.update((total) => Math.max(0, total - 1));
      }),
    );
  }

  getResults(id: string): Observable<SimulationResult> {
    return this.http.get<SimulationResult>(`${this.baseUrl}/${id}/results`);
  }

  upsertResults(id: string, payload: SimulationResultUpsert): Observable<SimulationResult> {
    return this.http.put<SimulationResult>(`${this.baseUrl}/${id}/results`, payload);
  }

  private replaceInList(updated: SimulationRun): void {
    this._runs.update((list) => list.map((r) => (r.id === updated.id ? updated : r)));
  }
}
