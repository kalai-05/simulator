import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { finalize } from 'rxjs';

import { LoadingService } from '../services/loading.service';

/**
 * Must be the outermost interceptor (first in app.config.ts's array) so it
 * wraps the *entire* lifecycle of a request, including any silent
 * refresh-and-retry that refresh.interceptor.ts performs further in —
 * otherwise the loading bar could flicker off after the initial 401 and
 * back on for the retry, instead of staying on continuously throughout.
 */
export const loadingInterceptor: HttpInterceptorFn = (req, next) => {
  const loading = inject(LoadingService);
  loading.start();
  return next(req).pipe(finalize(() => loading.stop()));
};
