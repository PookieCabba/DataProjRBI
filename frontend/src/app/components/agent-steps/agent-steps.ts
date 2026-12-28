// Panel that shows each step the NotebookLM agents took to reach the answer.
import { Component, computed, input } from '@angular/core';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatIconModule } from '@angular/material/icon';

import { AgentStep } from '../../models/api.models';

const STEP_LABELS: Record<string, { title: string; icon: string }> = {
  ask_notebook: { title: 'Asked NotebookLM about the rule', icon: 'menu_book' },
  get_schema: { title: 'Read the table columns and glossary', icon: 'table_chart' },
  run_sql: { title: 'Ran SQL on the customer table', icon: 'code' },
  pick_rules: { title: 'Chose the rules that apply', icon: 'rule' },
  no_sql: { title: 'Found that the table cannot check this', icon: 'block' },
  finish: { title: 'Wrote the final answer', icon: 'flag' },
};

const SENT_BACK_TITLES: Record<string, string> = {
  ask_notebook: 'Tried to ask NotebookLM',
  get_schema: 'Tried to read the table columns',
  run_sql: 'Tried to run SQL',
  finish: 'Tried to finish',
};

const OTHER_STEP = { title: 'Gave a reply the code could not read', icon: 'help_outline' };

@Component({
  selector: 'app-agent-steps',
  imports: [MatExpansionModule, MatIconModule],
  templateUrl: './agent-steps.html',
  styleUrl: './agent-steps.scss',
})
export class AgentStepsComponent {
  readonly steps = input.required<AgentStep[]>();

  protected readonly items = computed(() =>
    this.steps().map((step) => {
      const sentBack = step.status === 'sent_back';
      const label = STEP_LABELS[step.action] ?? OTHER_STEP;
      return {
        ...step,
        sentBack,
        icon: label.icon,
        title: (sentBack && SENT_BACK_TITLES[step.action]) || label.title,
        // A finished answer is already shown above the panel.
        showOutcome: step.action !== 'finish' || sentBack,
      };
    }),
  );

  protected readonly summary = computed(() => {
    const total = this.items().length;
    const sentBack = this.items().filter((item) => item.sentBack).length;
    const steps = `${total} ${total === 1 ? 'step' : 'steps'}`;
    return sentBack > 0 ? `${steps}, ${sentBack} sent back` : steps;
  });
}
