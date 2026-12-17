// Component rendering Plotly figures returned by the backend chart stage.
import {
  Component,
  ElementRef,
  HostListener,
  OnDestroy,
  effect,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import type * as PlotlyTypes from 'plotly.js-dist-min';

import { ChartPayload } from '../../models/api.models';

@Component({
  selector: 'app-chart-view',
  imports: [MatCardModule, MatIconModule, MatProgressBarModule],
  templateUrl: './chart-view.html',
  styleUrl: './chart-view.scss',
})
export class ChartViewComponent implements OnDestroy {
  readonly chart = input<ChartPayload | null>(null);
  readonly loading = input<boolean>(false);
  readonly error = input<string | null>(null);

  protected readonly renderError = signal<string | null>(null);
  private readonly chartContainer = viewChild<ElementRef<HTMLDivElement>>('chartContainer');
  private plotlyModule: typeof PlotlyTypes.default | null = null;

  constructor() {
    effect(() => {
      const payload = this.chart();
      const containerRef = this.chartContainer();
      if (!containerRef) {
        return;
      }

      void this.renderChart(containerRef.nativeElement, payload);
    });
  }

  private async getPlotly(): Promise<typeof PlotlyTypes.default> {
    if (!this.plotlyModule) {
      const mod = await import('plotly.js-dist-min');
      this.plotlyModule = mod.default;
    }
    return this.plotlyModule;
  }

  private async renderChart(el: HTMLDivElement, payload: ChartPayload | null): Promise<void> {
    try {
      const Plotly = await this.getPlotly();
      if (!payload || payload.spec.chart === 'none' || !payload.figure) {
        Plotly.purge(el);
        this.renderError.set(null);
        return;
      }

      const data = (payload.figure.data ?? []) as PlotlyTypes.Data[];
      const layout = {
        ...(payload.figure.layout ?? {}),
        autosize: true,
      } as Partial<PlotlyTypes.Layout>;
      await Plotly.newPlot(el, data, layout, { responsive: true, displaylogo: false });
      this.renderError.set(null);
    } catch {
      this.renderError.set('Could not render chart for this result.');
    }
  }

  @HostListener('window:resize')
  onWindowResize(): void {
    const containerRef = this.chartContainer();
    if (containerRef && this.chart() && this.plotlyModule) {
      void this.plotlyModule.Plots.resize(containerRef.nativeElement);
    }
  }

  ngOnDestroy(): void {
    const containerRef = this.chartContainer();
    if (containerRef && this.plotlyModule) {
      this.plotlyModule.purge(containerRef.nativeElement);
    }
  }
}
