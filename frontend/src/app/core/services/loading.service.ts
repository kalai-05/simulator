import { Injectable, computed, signal } from '@angular/core';

/**
 * Tracks how many HTTP requests are currently in flight, app-wide.
 * loading.interceptor.ts increments/decrements it around every request;
 * GlobalLoadingBarComponent reads isLoading() to show/hide a top-of-page
 * progress bar. A counter rather than a boolean because requests overlap —
 * a naive "set true on start, false on complete" would hide the bar the
 * moment the *first* of several concurrent requests finished, even with
 * others still pending.
 */
@Injectable({ providedIn: 'root' })
export class LoadingService {
  private readonly _activeRequests = signal(0);

  readonly isLoading = computed(() => this._activeRequests() > 0);

  start(): void {
    this._activeRequests.update((count) => count + 1);
  }

  stop(): void {
    this._activeRequests.update((count) => Math.max(0, count - 1));
  }
}
