// Angular unit test spec file for AgentStepsComponent.
import { TestBed } from '@angular/core/testing';

import { AgentStep } from '../../models/api.models';
import { AgentStepsComponent } from './agent-steps';

describe('AgentStepsComponent', () => {
  function render(steps: AgentStep[]): HTMLElement {
    const fixture = TestBed.createComponent(AgentStepsComponent);
    fixture.componentRef.setInput('steps', steps);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('lists every step in order and marks the ones that were sent back', () => {
    const el = render([
      { action: 'ask_notebook', input: 'How often?', outcome: 'Every 10 years.', status: 'ok' },
      {
        action: 'run_sql',
        input: 'SELECT 11',
        outcome: 'Not run: 11 is not stated.',
        status: 'sent_back',
      },
      { action: 'run_sql', input: 'SELECT 10', outcome: 'Row count: 1', status: 'ok' },
      { action: 'finish', input: '', outcome: 'Done.', status: 'ok' },
    ]);
    expect(el.textContent).toContain('4 steps, 1 sent back');
    const steps = Array.from(el.querySelectorAll('.step'));
    expect(steps.length).toBe(4);
    expect(steps[0].textContent).toContain('1. Asked NotebookLM about the rule');
    expect(steps[0].textContent).toContain('How often?');
    expect(steps[1].textContent).toContain('2. Tried to run SQL');
    expect(steps[1].textContent).toContain('Not run: 11 is not stated.');
    expect(el.querySelectorAll('.step-badge').length).toBe(1);
    expect(steps[2].querySelector('.step-sql')?.textContent).toBe('SELECT 10');
    expect(steps[3].textContent).not.toContain('Done.');
  });

  it('names the agent that did each step', () => {
    const el = render([
      { action: 'pick_rules', input: '', outcome: '- Para 42(1): x', status: 'ok', agent: 'Rules agent' },
      { action: 'no_sql', input: '', outcome: 'No review date.', status: 'ok', agent: 'Data agent' },
    ]);
    const steps = Array.from(el.querySelectorAll('.step'));
    expect(steps[0].textContent).toContain('1. Chose the rules that apply');
    expect(steps[0].querySelector('.step-agent')?.textContent).toBe('Rules agent');
    expect(steps[1].textContent).toContain('Found that the table cannot check this');
    expect(steps[1].textContent).toContain('No review date.');
  });

  it('shows unknown actions instead of hiding them', () => {
    const el = render([
      { action: 'unreadable', input: '', outcome: 'Refused: x', status: 'sent_back' },
    ]);
    expect(el.textContent).toContain('1 step, 1 sent back');
    expect(el.textContent).toContain('Gave a reply the code could not read');
  });
});
