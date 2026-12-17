// Main chat page container managing conversation turns, session state, and API calls.
import { Component, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSidenavModule } from '@angular/material/sidenav';

import { ChatMessage, Citation } from '../../models/api.models';
import { ApiService } from '../../services/api.service';
import { MessageListComponent } from '../message-list/message-list';
import { SourcePanelComponent } from '../source-panel/source-panel';

function createFallbackId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `msg-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

@Component({
  selector: 'app-chat-page',
  imports: [
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatSidenavModule,
    MessageListComponent,
    SourcePanelComponent,
  ],
  templateUrl: './chat-page.html',
  styleUrl: './chat-page.scss',
})
export class ChatPageComponent {
  private readonly api = inject(ApiService);

  readonly sessionId = input<string>(createFallbackId());

  protected readonly messages = signal<ChatMessage[]>([]);
  protected readonly draft = signal<string>('');
  protected readonly loading = signal<boolean>(false);
  protected readonly resetting = signal<boolean>(false);
  protected readonly error = signal<string | null>(null);
  protected readonly selectedCitation = signal<Citation | null>(null);

  protected onKeydown(event: KeyboardEvent): void {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      this.sendMessage();
    }
  }

  protected sendMessage(overrideText?: string): void {
    const text = (overrideText ?? this.draft()).trim();
    if (!text || this.loading() || this.resetting()) {
      return;
    }

    if (!overrideText) {
      this.draft.set('');
    }
    this.error.set(null);

    const userMessage: ChatMessage = {
      id: createFallbackId(),
      role: 'user',
      content: text,
    };
    this.messages.update((items) => [...items, userMessage]);
    this.loading.set(true);

    this.api.chat(this.sessionId(), text).subscribe({
      next: (res) => {
        this.loading.set(false);
        const assistantMessage: ChatMessage = {
          id: createFallbackId(),
          role: 'assistant',
          content: res.answer,
          response: res,
        };
        this.messages.update((items) => [...items, assistantMessage]);
      },
      error: (err: { error?: { detail?: string }; message?: string }) => {
        this.loading.set(false);
        const detail = err?.error?.detail;
        this.error.set(
          typeof detail === 'string'
            ? detail
            : 'Could not reach the chat backend. Please verify the API server is running.'
        );
      },
    });
  }

  protected onNewChat(): void {
    if (this.loading() || this.resetting()) {
      return;
    }
    this.resetting.set(true);
    this.error.set(null);

    this.api.resetChat(this.sessionId()).subscribe({
      next: () => {
        this.resetting.set(false);
        this.messages.set([]);
        this.selectedCitation.set(null);
        this.draft.set('');
      },
      error: (err: { error?: { detail?: string } }) => {
        this.resetting.set(false);
        const detail = err?.error?.detail;
        this.error.set(
          typeof detail === 'string'
            ? detail
            : 'Unable to reset chat session. Please try again.'
        );
      },
    });
  }

  protected onSelectCitation(citation: Citation): void {
    const current = this.selectedCitation();
    if (
      current &&
      current.para_path === citation.para_path &&
      current.pages === citation.pages &&
      current.excerpt === citation.excerpt
    ) {
      this.selectedCitation.set(null);
      return;
    }
    this.selectedCitation.set(citation);
  }

  protected closeSourcePanel(): void {
    this.selectedCitation.set(null);
  }
}

