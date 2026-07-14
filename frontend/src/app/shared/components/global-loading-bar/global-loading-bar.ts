import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { MatProgressBarModule } from '@angular/material/progress-bar';

import { LoadingService } from '../../../core/services/loading.service';

/**
 * Mounted once at the root (app.html), not inside the authenticated shell —
 * it needs to show on /login too (e.g. while the login request itself is
 * in flight), which sits outside ShellComponent entirely.
 */
@Component({
  selector: 'app-global-loading-bar',
  standalone: true,
  imports: [MatProgressBarModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (loading.isLoading()) {
      <mat-progress-bar mode="indeterminate" class="global-loading-bar" />
    }
  `,
  styles: [`
    .global-loading-bar {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      z-index: 2000;
    }
  `],
})
export class GlobalLoadingBarComponent {
  protected readonly loading = inject(LoadingService);
}
