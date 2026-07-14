import { HttpErrorResponse } from '@angular/common/http';
import { ErrorHandler, Injectable, NgZone, inject } from '@angular/core';

import { NotificationService } from '../services/notification.service';

/**
 * Angular's app-wide safety net for *uncaught* errors — template rendering
 * exceptions, synchronous bugs in component code, unhandled promise
 * rejections — distinct from error.interceptor.ts, which only ever sees
 * failed HTTP responses. Without this, an uncaught error in, say, a
 * computed() or a template expression crashes to the browser console with
 * no user-facing feedback at all (Angular's default ErrorHandler just
 * console.errors and otherwise does nothing).
 *
 * Registered via `{ provide: ErrorHandler, useClass: GlobalErrorHandler }`
 * in app.config.ts — Angular calls handleError() for anything that isn't
 * caught closer to its source.
 */
@Injectable()
export class GlobalErrorHandler implements ErrorHandler {
  // Field injection, not constructor injection: Angular constructs this
  // class through DI (a valid injection context) but *calls* handleError()
  // imperatively from arbitrary points in the app — injecting inside
  // handleError() itself would not have an active injection context.
  private readonly notification = inject(NotificationService);
  private readonly zone = inject(NgZone);

  handleError(error: unknown): void {
    if (error instanceof HttpErrorResponse) {
      // Already surfaced with proper request/response context by
      // error.interceptor.ts; logging again here would just be noise.
      console.error('[GlobalErrorHandler] HTTP error (handled by interceptor):', error);
      return;
    }

    console.error('[GlobalErrorHandler] Uncaught application error:', error);

    try {
      // handleError() can run outside Angular's zone (e.g. from a native
      // event callback); run the notification inside it so the resulting
      // snackbar is actually picked up by change detection.
      this.zone.run(() => {
        this.notification.error('Something went wrong. Please try again or refresh the page.');
      });
    } catch {
      // If showing the notification itself throws, swallow it -- letting
      // it escape would re-enter handleError() and risk an infinite loop.
    }
  }
}
