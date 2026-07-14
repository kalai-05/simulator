import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';

export type KpiTrend = 'up' | 'down' | 'neutral';

@Component({
  selector: 'app-kpi-card',
  standalone: true,
  imports: [MatCardModule, MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <mat-card class="kpi-card" appearance="outlined">
      <div class="kpi-card__icon" [class.kpi-card__icon--accent]="accent()">
        <mat-icon>{{ icon() }}</mat-icon>
      </div>
      <div class="kpi-card__body">
        <span class="kpi-card__label">{{ label() }}</span>
        <span class="kpi-card__value">{{ value() }}</span>
        @if (subtitle()) {
          <span class="kpi-card__subtitle" [class]="'kpi-card__subtitle--' + trend()">{{ subtitle() }}</span>
        }
      </div>
    </mat-card>
  `,
  styles: [`
    .kpi-card {
      display: flex;
      flex-direction: row;
      align-items: center;
      gap: 16px;
      padding: 16px 20px;
      height: 100%;
      box-sizing: border-box;
    }
    .kpi-card__icon {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 48px;
      height: 48px;
      border-radius: 12px;
      background: var(--mat-sys-surface-variant);
      color: var(--mat-sys-on-surface-variant);
      flex-shrink: 0;
    }
    .kpi-card__icon--accent {
      background: var(--mat-sys-primary-container);
      color: var(--mat-sys-on-primary-container);
    }
    .kpi-card__body {
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    .kpi-card__label {
      font: var(--mat-sys-label-medium);
      color: var(--mat-sys-on-surface-variant);
    }
    .kpi-card__value {
      font: var(--mat-sys-headline-small);
      color: var(--mat-sys-on-surface);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .kpi-card__subtitle {
      font: var(--mat-sys-label-small);
    }
    .kpi-card__subtitle--up { color: #1b8e3d; }
    .kpi-card__subtitle--down { color: #c62828; }
    .kpi-card__subtitle--neutral { color: var(--mat-sys-on-surface-variant); }
  `],
})
export class KpiCardComponent {
  readonly label = input.required<string>();
  readonly value = input.required<string>();
  readonly icon = input<string>('insights');
  readonly subtitle = input<string | null>(null);
  readonly trend = input<KpiTrend>('neutral');
  readonly accent = input<boolean>(false);
}
