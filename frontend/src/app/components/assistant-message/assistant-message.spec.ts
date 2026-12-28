// Angular unit test spec file for AssistantMessageComponent route 'both' rendering.
import { TestBed } from '@angular/core/testing';

import { ChatResponse, Citation } from '../../models/api.models';
import { AssistantMessageComponent } from './assistant-message';

describe('AssistantMessageComponent (route both)', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AssistantMessageComponent],
    }).compileComponents();
  });

  function makeBothResponse(overrides: Partial<ChatResponse> = {}): ChatResponse {
    return {
      route: 'both',
      standalone_question: 'How many high-risk customers are overdue for KYC?',
      answer:
        '**Applicable RBI KYC Rules:**\n- High-risk customers require KYC updation every 2 years. [Para 42(1), p. 42]\n\n' +
        '**Customer Data Result:**\n54 high-risk customers are overdue for periodic KYC updation.\n\n' +
        '**Assumptions:**\n- LAST_KYC_UPDATE_DATE tracks last KYC updation.\n\n' +
        '**Missing Data:**\n- Beneficial ownership verification flags are not in the customer table.',
      coverage: 'partial',
      reason: 'ok',
      rules: [
        {
          para_path: '42(1)',
          pages: '42',
          statement: 'High-risk customers require KYC updation at least once every 2 years.',
          parameters: { H: 2 },
        },
      ],
      citations: [
        {
          para_path: '42(1)',
          pages: '42',
          excerpt: 'Periodic updation shall be carried out at least once in every two years for high risk customers.',
        },
      ],
      data_question:
        'How many customers with RISK_CATEGORY H have LAST_KYC_UPDATE_DATE more than 2 years before today?',
      assumptions: ['LAST_KYC_UPDATE_DATE tracks last KYC updation.'],
      missing_data: ['Beneficial ownership verification flags are not in the customer table.'],
      sql: "SELECT COUNT(*) AS overdue_high_risk FROM customer WHERE RISK_CATEGORY = 'H'",
      columns: ['overdue_high_risk'],
      rows: [[54]],
      row_count: 1,
      chart: null,
      attempts: [],
      error: null,
      disclaimer: 'AI-generated; verify against the source Directions',
      ...overrides,
    };
  }

  it('renders Rule + Data badge, Rule card with clickable citation, table, collapsible lists, and SQL panel', () => {
    const fixture = TestBed.createComponent(AssistantMessageComponent);
    const resp = makeBothResponse();
    fixture.componentRef.setInput('response', resp);

    const emitted: Citation[] = [];
    fixture.componentInstance.selectCitation.subscribe((cite) => emitted.push(cite));
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;

    // Route badge
    const badge = el.querySelector('.route-badge');
    expect(badge?.textContent?.trim()).toBe('Rule + Data');

    // Rule card + statement + clickable citation chip
    const ruleCard = el.querySelector('.rule-card');
    expect(ruleCard).toBeTruthy();
    expect(ruleCard?.textContent).toContain(
      'High-risk customers require KYC updation at least once every 2 years.'
    );
    const chip = ruleCard?.querySelector('.source-chip') as HTMLElement | null;
    expect(chip).toBeTruthy();
    expect(chip?.textContent).toContain('Para 42(1), p. 42');
    chip?.click();
    expect(emitted.length).toBe(1);
    expect(emitted[0].para_path).toBe('42(1)');
    expect(emitted[0].excerpt).toContain('two years for high risk customers');

    // Data result panel + results table + SQL panel
    expect(el.querySelector('app-answer-panel')?.textContent).toContain(
      '54 high-risk customers are overdue for periodic KYC updation.'
    );
    expect(el.querySelector('app-results-table')).toBeTruthy();
    expect(el.querySelector('app-sql-panel')).toBeTruthy();

    // Collapsible Assumptions and Not verifiable from the data panels
    const assumptionsPanel = el.querySelector('.assumptions-panel');
    expect(assumptionsPanel).toBeTruthy();
    expect(assumptionsPanel?.textContent).toContain('Assumptions');
    expect(assumptionsPanel?.textContent).toContain(
      'LAST_KYC_UPDATE_DATE tracks last KYC updation.'
    );

    const missingPanel = el.querySelector('.missing-data-panel');
    expect(missingPanel).toBeTruthy();
    expect(missingPanel?.textContent).toContain('Not verifiable from the data');
    expect(missingPanel?.textContent).toContain(
      'Beneficial ownership verification flags are not in the customer table.'
    );
  });

  it('renders chart component when route both includes a chart payload', () => {
    const fixture = TestBed.createComponent(AssistantMessageComponent);
    fixture.componentRef.setInput(
      'response',
      makeBothResponse({
        chart: {
          spec: { chart: 'bar', x: 'RISK_CATEGORY', y: 'overdue_customers', title: 'Overdue KYC' },
          figure: { data: [{ type: 'bar', x: ['H'], y: [54] }], layout: { title: 'Overdue KYC' } },
        },
      })
    );
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('app-chart-view')).toBeTruthy();
  });

  it('shows the agent steps only when the answer has steps', () => {
    const fixture = TestBed.createComponent(AssistantMessageComponent);
    fixture.componentRef.setInput('response', makeBothResponse());
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('app-agent-steps')).toBeNull();

    const step = { action: 'get_schema', input: '', outcome: 'Table: customer', status: 'ok' as const };
    fixture.componentRef.setInput('response', makeBothResponse({ steps: [step] }));
    fixture.detectChanges();
    expect(el.querySelector('app-agent-steps')).toBeTruthy();
  });

  it('renders fallback text without table or SQL panel when rule is not found (coverage none)', () => {
    const fixture = TestBed.createComponent(AssistantMessageComponent);
    fixture.componentRef.setInput(
      'response',
      makeBothResponse({
        answer: 'The RBI KYC Directions do not specify this rule, so the customer database query was skipped.',
        coverage: 'none',
        rules: [],
        citations: [],
        assumptions: [],
        missing_data: [],
        sql: null,
        columns: [],
        rows: [],
        row_count: 0,
      })
    );
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.route-badge')?.textContent?.trim()).toBe('Rule + Data');
    expect(el.querySelector('.rule-card')).toBeNull();
    expect(el.querySelector('app-results-table')).toBeNull();
    expect(el.querySelector('app-sql-panel')).toBeNull();
    expect(el.querySelector('.answer-text')?.textContent).toContain(
      'customer database query was skipped'
    );
  });
});

