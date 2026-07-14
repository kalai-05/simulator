import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';

import { AuthService } from '../services/auth.service';

// Refreshing here would be meaningless (login/register have no token to
// refresh) or dangerous (a failed /auth/refresh call re-triggering itself).
const REFRESH_EXEMPT_ENDPOINTS = ['/auth/login', '/auth/register', '/auth/refresh'];

/**
 * On a 401, silently exchanges the refresh token for a new access token and
 * retries the original request once — the user only sees a login screen if
 * that retry *also* fails (no refresh token, or the refresh token itself is
 * rejected). Must run closer to the HTTP backend than error.interceptor.ts
 * in the interceptor chain (see app.config.ts) so it gets first look at the
 * 401, before the generic handler shows a "session expired" toast and logs
 * out — that fallback only fires once this recovery attempt has failed.
 */
export const refreshInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);

  if (REFRESH_EXEMPT_ENDPOINTS.some((path) => req.url.includes(path))) {
    return next(req);
  }

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      if (error.status !== 401 || !auth.hasRefreshToken()) {
        return throwError(() => error);
      }

      return auth.refreshAccessToken().pipe(
        switchMap((newAccessToken) => {
          const retriedReq = req.clone({ setHeaders: { Authorization: `Bearer ${newAccessToken}` } });
          return next(retriedReq);
        }),
        // Refresh itself failed (expired/invalid refresh token) -- let the
        // original 401 propagate so error.interceptor.ts's logout path runs.
        catchError(() => throwError(() => error)),
      );
    }),
  );
};
