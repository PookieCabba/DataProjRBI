import { Component, computed, input, output } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatIconModule } from '@angular/material/icon';

import { ChatResponse, Citation } from '../../models/api.models';
import { AnswerPanelComponent } from '../answer-panel/answer-panel';
import { ChartViewComponent } from '../chart-view/chart-view';
import { ResultsTableComponent } from '../results-table/results-table';
import { SourceChipComponent } from '../source-chip/source-chip';
import { SqlPanelComponent } from '../sql-panel/sql-panel';

@Component({
  selector: 'app-assistant-message',
  imports: [
    MatCardModule,
    MatChipsModule,
    MatIconModule,
    AnswerPanelComponent,
    ChartViewComponent,
    ResultsTableComponent,
    SqlPanelComponent,
    SourceChipComponent,
  ],
  templateUrl: './assistant-message.html',
  styleUrl: './assistant-message.scss',
})
export class AssistantMessageComponent {
  readonly response = input.required<ChatResponse>();
  readonly selectedCitation = input<Citation | null>(null);

  readonly selectCitation = output<Citation>();

  protected readonly routeBadge = computed(() => {
    const route = this.response().route;
    switch (route) {
      case 'rules':
        return { label: 'Rules', cssClass: 'route-rules' };
      case 'data':
        return { label: 'Data', cssClass: 'route-data' };
      case 'both':
        return { label: 'Rule + Data', cssClass: 'route-both' };
      case 'smalltalk':
        return { label: 'Assistant', cssClass: 'route-other' };
      case 'out_of_scope':
        return { label: 'Out of scope', cssClass: 'route-other' };
      default:
        return { label: route || 'Assistant', cssClass: 'route-other' };
    }
  });

  protected readonly isDataRoute = computed(() => this.response().route === 'data');

  protected readonly coverageNote = computed(() => {
    const cov = this.response().coverage;
    if (cov === 'partial') {
      return 'Partial coverage: the retrieved directions only partially address this question.';
    }
    if (cov === 'none') {
      return 'No coverage: no matching directions or results were found for this question.';
    }
    return null;
  });

  protected isCitationSelected(cite: Citation): boolean {
    const active = this.selectedCitation();
    if (!active) {
      return false;
    }
    return (
      active.para_path === cite.para_path &&
      active.pages === cite.pages &&
      active.excerpt === cite.excerpt
    );
  }
}

