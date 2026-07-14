import { ChangeDetectionStrategy, Component, ElementRef, OnDestroy, afterNextRender, effect, input, viewChild } from '@angular/core';
import { Chart, ChartConfiguration, ChartType, registerables } from 'chart.js';

Chart.register(...registerables);

/**
 * One reusable Chart.js wrapper for the whole app (line/bar/doughnut/etc.,
 * selected via `type`) instead of a separate component per chart flavour —
 * Chart.js itself already provides that variation via its `type` option, so
 * a second layer of per-type components would just be duplication.
 */
@Component({
  selector: 'app-chart',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<canvas #canvas></canvas>`,
  styles: [`
    :host { display: block; position: relative; width: 100%; height: 100%; min-height: 240px; }
    canvas { max-width: 100%; }
  `],
})
export class ChartComponent implements OnDestroy {
  readonly type = input.required<ChartType>();
  readonly data = input.required<ChartConfiguration['data']>();
  readonly options = input<ChartConfiguration['options']>();

  private readonly canvasRef = viewChild.required<ElementRef<HTMLCanvasElement>>('canvas');
  private chart: Chart | null = null;

  constructor() {
    afterNextRender(() => this.createChart());

    effect(() => {
      const data = this.data();
      const options = this.options();
      if (!this.chart) {
        return;
      }
      this.chart.data = data;
      this.chart.options = { responsive: true, maintainAspectRatio: false, ...options };
      this.chart.update();
    });
  }

  ngOnDestroy(): void {
    this.chart?.destroy();
  }

  /** PNG data URL of the chart's current render — used by
   * ReportExportService to embed a static snapshot in generated PDFs,
   * since a <canvas> obviously can't be embedded directly in a PDF byte
   * stream. Returns null if the chart hasn't rendered yet (e.g. called
   * before afterNextRender has fired). */
  toBase64Image(): string | null {
    return this.chart?.toBase64Image() ?? null;
  }

  private createChart(): void {
    this.chart = new Chart(this.canvasRef().nativeElement, {
      type: this.type(),
      data: this.data(),
      options: { responsive: true, maintainAspectRatio: false, ...this.options() },
    });
  }
}
