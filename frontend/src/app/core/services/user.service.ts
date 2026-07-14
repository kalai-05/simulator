import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

import { environment } from '../../../environments/environment';
import { PaginatedResponse } from '../models/pagination.model';
import { User, UserUpdate } from '../models/user.model';

@Injectable({ providedIn: 'root' })
export class UserService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiBaseUrl}/users`;

  private readonly _users = signal<User[]>([]);
  readonly users = this._users.asReadonly();

  list(offset = 0, limit = 50): Observable<PaginatedResponse<User>> {
    const params = new HttpParams().set('offset', offset).set('limit', limit);
    return this.http
      .get<PaginatedResponse<User>>(this.baseUrl, { params })
      .pipe(tap((page) => this._users.set(page.items)));
  }

  update(id: string, payload: UserUpdate): Observable<User> {
    return this.http.patch<User>(`${this.baseUrl}/${id}`, payload).pipe(
      tap((updated) => this._users.update((list) => list.map((u) => (u.id === id ? updated : u)))),
    );
  }

  deactivate(id: string): Observable<void> {
    return this.http
      .delete<void>(`${this.baseUrl}/${id}`)
      .pipe(tap(() => this._users.update((list) => list.filter((u) => u.id !== id))));
  }
}
