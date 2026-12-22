// Button that files a rules answer into the wiki and shows the result.
import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, input, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';

import { ApiService } from '../../services/api.service';

type SaveState = 'idle' | 'saving' | 'saved' | 'already_saved' | 'error';

@Component({
  selector: 'app-save-wiki-button',
  imports: [MatButtonModule, MatIconModule],
  templateUrl: './save-wiki-button.html',
  styleUrl: './save-wiki-button.scss',
})
export class SaveWikiButtonComponent {
  private readonly api = inject(ApiService);

  readonly sessionId = input.required<string>();
  readonly question = input.required<string>();

  protected readonly state = signal<SaveState>('idle');
  protected readonly errorText = signal('');

  protected save(): void {
    this.state.set('saving');
    this.api.saveToWiki(this.sessionId(), this.question()).subscribe({
      next: (res) => this.state.set(res.status),
      error: (err: HttpErrorResponse) => {
        const detail: unknown = err.error?.detail;
        this.errorText.set(typeof detail === 'string' ? detail : 'Could not save to the wiki.');
        this.state.set('error');
      },
    });
  }
}
