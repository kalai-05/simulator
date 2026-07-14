import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-empty-state',
  standalone: true,
  imports: [MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="empty-state">
      <mat-icon class="empty-state__icon">{{ icon() }}</mat-icon>
      <p class="empty-state__title">{{ title() }}</p>
      @if (description()) {
        <p class="empty-state__description">{{ description() }}</p>
      }
      <ng-content />
    </div>
  `,
  styles: [`
    .empty-state {
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      padding: 48px 24px;
      color: var(--mat-sys-on-surface-variant);
    }
    .empty-state__icon {
      font-size: 40px;
      width: 40px;
      height: 40px;
      opacity: 0.6;
      margin-bottom: 12px;
    }
    .empty-state__title {
      font: var(--mat-sys-title-medium);
      margin: 0 0 4px;
      color: var(--mat-sys-on-surface);
    }
    .empty-state__description {
      font: var(--mat-sys-body-medium);
      margin: 0 0 16px;
      max-width: 420px;
    }
  `],
})
export class EmptyStateComponent {
  readonly icon = input<string>('inbox');
  readonly title = input.required<string>();
  readonly description = input<string | null>(null);
}
