// Component displaying plain-English answers, errors, and source citations.
import { Component, input } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';

@Component({
  selector: 'app-answer-panel',
  imports: [MatCardModule, MatIconModule, MatProgressBarModule],
  templateUrl: './answer-panel.html',
  styleUrl: './answer-panel.scss',
})
export class AnswerPanelComponent {
  readonly explanation = input<string | null>(null);
  readonly loading = input<boolean>(false);
  readonly error = input<string | null>(null);
}

