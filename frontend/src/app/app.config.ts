import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  ApplicationConfig,
  ErrorHandler,
  inject,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
  provideZoneChangeDetection,
} from '@angular/core';
import { provideAnimationsAsync } from '@angular/platform-browser/animations/async';
import { provideRouter } from '@angular/router';
import { catchError, firstValueFrom, of } from 'rxjs';

import { routes } from './app.routes';
import { GlobalErrorHandler } from './core/error-handlers/global-error-handler';
import { authInterceptor } from './core/interceptors/auth.interceptor';
import { errorInterceptor } from './core/interceptors/error.interceptor';
import { loadingInterceptor } from './core/interceptors/loading.interceptor';
import { refreshInterceptor } from './core/interceptors/refresh.interceptor';
import { AuthService } from './core/services/auth.service';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideRouter(routes),
    provideAnimationsAsync(),
    // Order matters — Angular runs interceptors request-wise in this order
    // and response-wise in reverse, so:
    //  1. loadingInterceptor   (outermost: brackets the *whole* lifecycle,
    //                           including any retry refreshInterceptor does)
    //  2. authInterceptor      (attaches the current access token)
    //  3. errorInterceptor     (final fallback: snackbar + logout)
    //  4. refreshInterceptor   (innermost: first to see a raw 401, gets the
    //                           first attempt at silently recovering from it
    //                           before errorInterceptor ever sees the error)
    provideHttpClient(
      withInterceptors([loadingInterceptor, authInterceptor, errorInterceptor, refreshInterceptor]),
    ),
    { provide: ErrorHandler, useClass: GlobalErrorHandler },
    // A stored access token only proves *authentication*; every RBAC check
    // in the app (AuthService.hasRole, the toolbar's user display) reads
    // currentUser(), which is otherwise only populated by the login/settings
    // pages. Without this, a page refresh or deep link on any other route
    // leaves currentUser() null — hasRole() then silently returns false for
    // a legitimately authorized user, hiding buttons they should see. Fetch
    // it once at bootstrap, before routes render, whenever a token exists.
    provideAppInitializer(() => {
      const auth = inject(AuthService);
      if (!auth.isAuthenticated()) {
        return Promise.resolve();
      }
      return firstValueFrom(auth.fetchCurrentUser().pipe(catchError(() => of(null))));
    }),
  ],
};
