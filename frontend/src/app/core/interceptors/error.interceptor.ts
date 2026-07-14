import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, throwError } from 'rxjs';

import { ApiError } from '../models/api-error.model';
import { AuthService } from '../services/auth.service';
import { NotificationService } from '../services/notification.service';

// The login/register forms show their own inline error state — the global
// handler stays out of the way for these so a bad-password attempt doesn't
// also trigger a redundant snackbar (or, worse, an auto-logout: there is no
// session to expire on a failed login in the first place).
const AUTH_ENDPOINTS_HANDLED_INLINE = ['/auth/login', '/auth/register'];

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const notification = inject(NotificationService);

  const isHandledInline = AUTH_ENDPOINTS_HANDLED_INLINE.some((path) => req.url.includes(path));

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      if (isHandledInline) {
        return throwError(() => error);
      }

      if (error.status === 401) {
        auth.logout();
        notification.error('Your session has expired. Please sign in again.');
        return throwError(() => error);
      }

      // 404 on a GET is routinely a normal "doesn't exist yet" state (e.g.
      // a simulation with no results posted yet) — the handful of
      // components that care already render their own empty state for it
      // (see SimulationsComponent, ReportsComponent). Surfacing it as a red
      // toast on top of that empty state would be redundant, alarming UX
      // noise for something that isn't actually an error.
      if (error.status === 404) {
        return throwError(() => error);
      }

      const apiError = error.error as ApiError | undefined;
      notification.error(apiError?.message ?? 'An unexpected error occurred.');
      return throwError(() => error);
    }),
  );
};
