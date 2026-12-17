// Compact clickable citation chip linking to an RBI circular paragraph.
import { Component, computed, input, output } from '@angular/core';
import { MatChipsModule } from '@angular/material/chips';
import { MatIconModule } from '@angular/material/icon';

import { Citation } from '../../models/api.models';

@Component({
  selector: 'app-source-chip',
  imports: [MatChipsModule, MatIconModule],
  templateUrl: './source-chip.html',
  styleUrl: './source-chip.scss',
})
export class SourceChipComponent {
  readonly citation = input.required<Citation>();
  readonly selected = input<boolean>(false);

  readonly selectCitation = output<Citation>();

  protected readonly label = computed(() => {
    const cite = this.citation();
    const rawPara = (cite.para_path ?? '').trim();
    const paraLabel = rawPara
      ? /^para\b/i.test(rawPara)
        ? rawPara
        : `Para ${rawPara}`
      : 'Source';
    const rawPages = (cite.pages ?? '').trim();
    return rawPages ? `${paraLabel}, p. ${rawPages}` : paraLabel;
  });

  protected onSelect(): void {
    this.selectCitation.emit(this.citation());
  }
}

