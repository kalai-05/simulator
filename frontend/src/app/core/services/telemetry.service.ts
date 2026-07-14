import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { EMPTY, Observable, expand, reduce } from 'rxjs';

import { environment } from '../../../environments/environment';
import { BulkImportResult } from '../models/bulk-import.model';
import { PaginatedResponse } from '../models/pagination.model';
import { TelemetrySeries, TelemetrySummary } from '../models/telemetry-summary.model';
import { CarbonLog, EnergyLog, TrafficLog } from '../models/telemetry.model';

export type LogKind = 'traffic-logs' | 'energy-logs' | 'carbon-logs';

// The API caps each page at 1000 rows (see routers/telemetry.py); a full
// 100-station, 96-step run produces 9,600 rows per log type, so charts need
// every page fetched and flattened, not just the first one.
const MAX_PAGE_SIZE = 1000;

/**
 * Traffic/Energy/Carbon logs all share the same
 * /simulations/{run_id}/{kind}-logs shape on the backend (see
 * app/api/v1/routers/telemetry.py) — one service with three thin method
 * groups instead of three near-identical services.
 */
@Injectable({ providedIn: 'root' })
export class TelemetryService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = environment.apiBaseUrl;

  listAllTrafficLogs(runId: string, baseStationId?: string): Observable<TrafficLog[]> {
    return this.listAllPages<TrafficLog>(runId, 'traffic-logs', baseStationId);
  }

  listAllEnergyLogs(runId: string, baseStationId?: string): Observable<EnergyLog[]> {
    return this.listAllPages<EnergyLog>(runId, 'energy-logs', baseStationId);
  }

  listAllCarbonLogs(runId: string, baseStationId?: string): Observable<CarbonLog[]> {
    return this.listAllPages<CarbonLog>(runId, 'carbon-logs', baseStationId);
  }

  /** Server-computed KPI rollups for a run — a few numbers instead of every
   * telemetry row. Preferred over listAll* for the dashboards. */
  getSummary(runId: string): Observable<TelemetrySummary> {
    return this.http.get<TelemetrySummary>(`${this.baseUrl}/simulations/${runId}/telemetry/summary`);
  }

  /** Per-step fleet aggregates for the time-series charts. */
  getSeries(runId: string): Observable<TelemetrySeries> {
    return this.http.get<TelemetrySeries>(`${this.baseUrl}/simulations/${runId}/telemetry/series`);
  }

  /** Bulk import log rows into a run, keyed by log kind. Returns a
   * partial-success report from the matching /{kind}-logs/bulk endpoint. */
  bulkImport(
    runId: string,
    kind: LogKind,
    records: Record<string, unknown>[],
  ): Observable<BulkImportResult> {
    return this.http.post<BulkImportResult>(
      `${this.baseUrl}/simulations/${runId}/${kind}/bulk`,
      records,
    );
  }

  private list<T>(
    runId: string,
    kind: LogKind,
    baseStationId: string | undefined,
    offset: number,
    limit: number,
  ): Observable<PaginatedResponse<T>> {
    let params = new HttpParams().set('offset', offset).set('limit', limit);
    if (baseStationId) {
      params = params.set('base_station_id', baseStationId);
    }
    return this.http.get<PaginatedResponse<T>>(`${this.baseUrl}/simulations/${runId}/${kind}`, { params });
  }

  /** Fetches every page for a run/kind and flattens them into one array. */
  private listAllPages<T>(runId: string, kind: LogKind, baseStationId?: string): Observable<T[]> {
    return this.list<T>(runId, kind, baseStationId, 0, MAX_PAGE_SIZE).pipe(
      expand((page) =>
        page.offset + page.items.length < page.total
          ? this.list<T>(runId, kind, baseStationId, page.offset + MAX_PAGE_SIZE, MAX_PAGE_SIZE)
          : EMPTY,
      ),
      reduce((all, page) => [...all, ...page.items], [] as T[]),
    );
  }
}
