// Component displaying the generated SQLite query with copy support.
import { Component, input, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';

@Component({
  selector: 'app-sql-panel',
  imports: [MatButtonModule, MatExpansionModule, MatIconModule, MatProgressBarModule],
  templateUrl: './sql-panel.html',
  styleUrl: './sql-panel.scss',
})
export class SqlPanelComponent {
  readonly sql = input<string | null>(null);
  readonly attempts = input<string[]>([]);
  readonly loading = input<boolean>(false);
  readonly error = input<string | null>(null);

  protected readonly copied = signal<boolean>(false);

  protected copySql(): void {
    const query = this.sql();
    if (!query || typeof navigator === 'undefined' || !navigator.clipboard) {
      return;
    }
    void navigator.clipboard.writeText(query).then(() => {
      this.copied.set(true);
      setTimeout(() => this.copied.set(false), 1500);
    });
  }
}

