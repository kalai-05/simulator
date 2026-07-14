import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, shareReplay, tap, throwError } from 'rxjs';

import { environment } from '../../../environments/environment';
import { Token, User, UserCreate, UserRole } from '../models/user.model';

const ACCESS_TOKEN_KEY = 'green6g.access_token';
const REFRESH_TOKEN_KEY = 'green6g.refresh_token';

/**
 * Holds auth state as signals (token + current user) and talks to the
 * FastAPI backend's OAuth2-password-flow /auth endpoints. Tokens persist in
 * localStorage so a page refresh doesn't log the user out — the standard,
 * pragmatic choice for a Bearer-token SPA (an httpOnly-cookie session would
 * be more XSS-resistant, but requires the backend to issue/read cookies,
 * which app/api/v1/routers/auth.py does not do).
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly baseUrl = `${environment.apiBaseUrl}/auth`;

  private readonly _accessToken = signal<string | null>(localStorage.getItem(ACCESS_TOKEN_KEY));
  private readonly _currentUser = signal<User | null>(null);

  readonly accessToken = this._accessToken.asReadonly();
  readonly currentUser = this._currentUser.asReadonly();
  readonly isAuthenticated = computed(() => this._accessToken() !== null);

  // Coalesces concurrent 401s into a single HTTP refresh call: if three
  // requests fail at once because the access token just expired, they
  // should share one /auth/refresh round-trip and all resume with the same
  // new token, not fire three redundant (and, if the backend ever moves to
  // single-use rotating refresh tokens, mutually-invalidating) refreshes.
  private refreshInProgress$: Observable<string> | null = null;

  login(email: string, password: string): Observable<Token> {
    const body = new URLSearchParams();
    body.set('username', email);
    body.set('password', password);

    return this.http
      .post<Token>(`${this.baseUrl}/login`, body.toString(), {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      })
      .pipe(tap((token) => this.storeToken(token)));
  }

  register(payload: UserCreate): Observable<User> {
    return this.http.post<User>(`${this.baseUrl}/register`, payload);
  }

  fetchCurrentUser(): Observable<User> {
    return this.http.get<User>(`${this.baseUrl}/me`).pipe(tap((user) => this._currentUser.set(user)));
  }

  hasRefreshToken(): boolean {
    return localStorage.getItem(REFRESH_TOKEN_KEY) !== null;
  }

  /** Silently exchanges the stored refresh token for a new access/refresh
   * pair. Used by refresh.interceptor.ts to recover from an expired access
   * token without forcing the user to log in again. Deliberately bypasses
   * AuthService.login()'s response handling since this hits a different
   * endpoint with a different request shape (JSON body, not a form). */
  refreshAccessToken(): Observable<string> {
    if (this.refreshInProgress$) {
      return this.refreshInProgress$;
    }

    const refreshToken = localStorage.getItem(REFRESH_TOKEN_KEY);
    if (!refreshToken) {
      return throwError(() => new Error('No refresh token available'));
    }

    this.refreshInProgress$ = this.http.post<Token>(`${this.baseUrl}/refresh`, { refresh_token: refreshToken }).pipe(
      tap((token) => this.storeToken(token)),
      map((token) => token.access_token),
      shareReplay(1),
      catchError((error) => {
        // A rejected refresh token means the session is genuinely over —
        // clear it now so no further requests keep retrying against it.
        this.clearStoredTokens();
        return throwError(() => error);
      }),
      finalize(() => {
        this.refreshInProgress$ = null;
      }),
    );
    return this.refreshInProgress$;
  }

  logout(): void {
    this.clearStoredTokens();
    this._currentUser.set(null);
    this.router.navigateByUrl('/login');
  }

  hasRole(...roles: UserRole[]): boolean {
    const user = this._currentUser();
    return user !== null && roles.includes(user.role);
  }

  private storeToken(token: Token): void {
    localStorage.setItem(ACCESS_TOKEN_KEY, token.access_token);
    localStorage.setItem(REFRESH_TOKEN_KEY, token.refresh_token);
    this._accessToken.set(token.access_token);
  }

  private clearStoredTokens(): void {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    this._accessToken.set(null);
  }
}
