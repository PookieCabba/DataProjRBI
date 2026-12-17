// Input form component for submitting natural-language questions.
import { Component, effect, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';

const EXAMPLE_QUESTIONS: readonly string[] = [
  'Break down customer counts by gender.',
  'Which 5 pincodes have the most senior citizens and super-senior citizens?',
  'How many customers were created each year since 2020?',
];

@Component({
  selector: 'app-question-form',
  imports: [
    FormsModule,
    MatButtonModule,
    MatCardModule,
    MatChipsModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatProgressBarModule,
  ],
  templateUrl: './question-form.html',
  styleUrl: './question-form.scss',
})
export class QuestionFormComponent {
  readonly loading = input<boolean>(false);
  readonly disabled = input<boolean>(false);
  readonly initialQuestion = input<string>('');
  readonly error = input<string | null>(null);

  readonly submitQuestion = output<string>();

  protected readonly questionText = signal<string>('');
  protected readonly examples = EXAMPLE_QUESTIONS;

  constructor() {
    effect(() => {
      const next = this.initialQuestion();
      if (next) {
        this.questionText.set(next);
      }
    });
  }

  protected onSubmit(): void {
    const trimmed = this.questionText().trim();
    if (!trimmed || this.loading() || this.disabled()) {
      return;
    }
    this.submitQuestion.emit(trimmed);
  }

  protected onKeydown(event: KeyboardEvent): void {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      this.onSubmit();
    }
  }

  protected selectExample(example: string): void {
    this.questionText.set(example);
    if (!this.loading() && !this.disabled()) {
      this.submitQuestion.emit(example);
    }
  }
}

