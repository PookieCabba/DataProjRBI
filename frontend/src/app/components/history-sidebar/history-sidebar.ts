// Sidebar component listing recent questions and session controls.
import { Component, input, output } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { MatListModule } from '@angular/material/list';

@Component({
  selector: 'app-history-sidebar',
  imports: [MatIconModule, MatListModule],
  templateUrl: './history-sidebar.html',
  styleUrl: './history-sidebar.scss',
})
export class HistorySidebarComponent {
  readonly items = input<string[]>([]);
  readonly loading = input<boolean>(false);
  readonly error = input<string | null>(null);

  readonly selectQuestion = output<string>();

  protected onSelect(question: string): void {
    if (this.loading()) {
      return;
    }
    this.selectQuestion.emit(question);
  }
}

