// Component rendering a single assistant chat turn with SQL, table, chart, and citations.
import { Component, computed, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatIconModule } from '@angular/material/icon';

import { ChatResponse, Citation, HybridRule } from '../../models/api.models';
import { AgentStepsComponent } from '../agent-steps/agent-steps';
import { AnswerPanelComponent } from '../answer-panel/answer-panel';
import { ChartViewComponent } from '../chart-view/chart-view';
import { ResultsTableComponent } from '../results-table/results-table';
import { SaveWikiButtonComponent } from '../save-wiki-button/save-wiki-button';
import { SourceChipComponent } from '../source-chip/source-chip';
import { SqlPanelComponent } from '../sql-panel/sql-panel';

const DATA_SECTION_RE = /\*\*Customer Data Result:\*\*\s*([\s\S]*?)(?:\n\n\*\*|$)/i;

@Component({
  selector: 'app-assistant-message',
  imports: [
    MatButtonModule,
    MatCardModule,
    MatChipsModule,
    MatExpansionModule,
    MatIconModule,
    AgentStepsComponent,
    AnswerPanelComponent,
    ChartViewComponent,
    ResultsTableComponent,
    SaveWikiButtonComponent,
    SqlPanelComponent,
    SourceChipComponent,
  ],
  templateUrl: './assistant-message.html',
  styleUrl: './assistant-message.scss',
})
export class AssistantMessageComponent {
  readonly response = input.required<ChatResponse>();
  readonly selectedCitation = input<Citation | null>(null);
  readonly sessionId = input<string>('');

  readonly selectCitation = output<Citation>();
  readonly retry = output<void>();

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
  protected readonly isBothRoute = computed(() => this.response().route === 'both');

  protected readonly hybridRules = computed<HybridRule[]>(() => this.response().rules ?? []);
  protected readonly assumptions = computed<string[]>(() => this.response().assumptions ?? []);
  protected readonly missingData = computed<string[]>(() => this.response().missing_data ?? []);

  protected readonly hasHybridStructuredContent = computed(() => {
    const res = this.response();
    return (
      this.hybridRules().length > 0 ||
      this.assumptions().length > 0 ||
      this.missingData().length > 0 ||
      Boolean(res.sql) ||
      res.columns.length > 0 ||
      res.row_count > 0
    );
  });

  protected readonly hybridDataExplanation = computed<string | null>(() => {
    const answer = this.response().answer || '';
    const match = DATA_SECTION_RE.exec(answer);
    if (match && match[1].trim()) {
      return match[1].trim();
    }
    return null;
  });

  protected readonly coverageNote = computed(() => {
    const cov = this.response().coverage;
    if (cov === 'partial') {
      return 'Partial coverage: the retrieved directions only partially address this question.';
    }
    return null;
  });

  protected citationForRule(rule: HybridRule): Citation {
    const existing = this.response().citations.find((c) => c.para_path === rule.para_path);
    if (existing) {
      return existing;
    }
    return {
      para_path: rule.para_path,
      pages: rule.pages ?? '',
      excerpt: '',
    };
  }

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

