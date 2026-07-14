import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

import { environment } from '../../../environments/environment';
import { BulkImportResult } from '../models/bulk-import.model';
import {
  BaseStation,
  BaseStationCreate,
  BaseStationUpdate,
  StationStatus,
  StationType,
} from '../models/base-station.model';
import { PaginatedResponse } from '../models/pagination.model';

export interface BaseStationFilters {
  status?: StationStatus;
  station_type?: StationType;
  region?: string;
  offset?: number;
  limit?: number;
}

/**
 * Owns the base-station list as a signal so every page that injects this
 * service (Base Stations, Dashboard) sees the same live state without
 * re-fetching — write operations (create/update/remove) refresh the signal
 * themselves so the table never goes stale after an action.
 */
@Injectable({ providedIn: 'root' })
export class BaseStationService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiBaseUrl}/base-stations`;

  private readonly _stations = signal<BaseStation[]>([]);
  private readonly _total = signal(0);
  private readonly _loading = signal(false);

  readonly stations = this._stations.asReadonly();
  readonly total = this._total.asReadonly();
  readonly loading = this._loading.asReadonly();

  list(filters: BaseStationFilters = {}): Observable<PaginatedResponse<BaseStation>> {
    this._loading.set(true);
    let params = new HttpParams();
    for (const [key, value] of Object.entries(filters)) {
      if (value !== undefined && value !== null && value !== '') {
        params = params.set(key, String(value));
      }
    }

    return this.http.get<PaginatedResponse<BaseStation>>(this.baseUrl, { params }).pipe(
      tap((page) => {
        this._stations.set(page.items);
        this._total.set(page.total);
        this._loading.set(false);
      }),
    );
  }

  create(payload: BaseStationCreate): Observable<BaseStation> {
    return this.http.post<BaseStation>(this.baseUrl, payload).pipe(
      tap((station) => {
        this._stations.update((list) => [station, ...list]);
        this._total.update((total) => total + 1);
      }),
    );
  }

  /** Bulk import. Returns a partial-success report; the caller refreshes the
   * list afterwards since an unknown number of rows may have been created. */
  bulkImport(records: Record<string, unknown>[]): Observable<BulkImportResult> {
    return this.http.post<BulkImportResult>(`${this.baseUrl}/bulk`, records);
  }

  update(id: string, payload: BaseStationUpdate): Observable<BaseStation> {
    return this.http.put<BaseStation>(`${this.baseUrl}/${id}`, payload).pipe(
      tap((updated) => {
        this._stations.update((list) => list.map((s) => (s.id === id ? updated : s)));
      }),
    );
  }

  remove(id: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/${id}`).pipe(
      tap(() => {
        this._stations.update((list) => list.filter((s) => s.id !== id));
        this._total.update((total) => Math.max(0, total - 1));
      }),
    );
  }
}
