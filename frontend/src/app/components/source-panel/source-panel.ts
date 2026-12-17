// Drawer panel displaying full RBI circular citation excerpts.
import { Component, computed, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDividerModule } from '@angular/material/divider';
import { MatIconModule } from '@angular/material/icon';

import { Citation } from '../../models/api.models';

@Component({
  selector: 'app-source-panel',
  imports: [MatButtonModule, MatDividerModule, MatIconModule],
  templateUrl: './source-panel.html',
  styleUrl: './source-panel.scss',
})
export class SourcePanelComponent {
  readonly citation = input<Citation | null>(null);
  readonly closePanel = output<void>();

  protected readonly heading = computed(() => {
    const cite = this.citation();
    if (!cite) {
      return 'Source Excerpt';
    }
    const rawPara = (cite.para_path ?? '').trim();
    const paraLabel = rawPara
      ? /^para\b/i.test(rawPara)
        ? rawPara
        : `Para ${rawPara}`
      : 'Source';
    const rawPages = (cite.pages ?? '').trim();
    return rawPages ? `${paraLabel}, p. ${rawPages}` : paraLabel;
  });
}

