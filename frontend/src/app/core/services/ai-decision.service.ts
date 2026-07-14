import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { EMPTY, Observable, expand, reduce } from 'rxjs';

import { environment } from '../../../environments/environment';
import { AIDecision } from '../models/ai-decision.model';
import { PaginatedResponse } from '../models/pagination.model';

const MAX_PAGE_SIZE = 1000;

@Injectable({ providedIn: 'root' })
export class AiDecisionService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = environment.apiBaseUrl;

  list(runId: string, baseStationId?: string, offset = 0, limit = 500): Observable<PaginatedResponse<AIDecision>> {
    let params = new HttpParams().set('offset', offset).set('limit', limit);
    if (baseStationId) {
      params = params.set('base_station_id', baseStationId);
    }
    return this.http.get<PaginatedResponse<AIDecision>>(
      `${this.baseUrl}/simulations/${runId}/ai-decisions`,
      { params },
    );
  }

  /** Fetches every page for a run and flattens them into one array —
   * a full AI-Optimized run can log thousands of decisions, well beyond
   * the API's single-page cap. */
  listAll(runId: string, baseStationId?: string): Observable<AIDecision[]> {
    return this.list(runId, baseStationId, 0, MAX_PAGE_SIZE).pipe(
      expand((page) =>
        page.offset + page.items.length < page.total
          ? this.list(runId, baseStationId, page.offset + MAX_PAGE_SIZE, MAX_PAGE_SIZE)
          : EMPTY,
      ),
      reduce((all, page) => [...all, ...page.items], [] as AIDecision[]),
    );
  }
}
