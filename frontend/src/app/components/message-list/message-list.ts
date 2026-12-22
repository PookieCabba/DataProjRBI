// Component rendering the scrollable list of user and assistant chat messages.
import { Component, ElementRef, computed, effect, input, output, viewChild } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatIconModule } from '@angular/material/icon';

import { ChatMessage, Citation } from '../../models/api.models';
import { AssistantMessageComponent } from '../assistant-message/assistant-message';

export interface ExamplePrompt {
  category: 'Rules' | 'Data';
  text: string;
}

const CHAT_EXAMPLES: readonly ExamplePrompt[] = [
  {
    category: 'Rules',
    text: 'What are the KYC requirements for Politically Exposed Persons (PEPs)?',
  },
  {
    category: 'Rules',
    text: 'How often should KYC be updated for high-risk customers?',
  },
  {
    category: 'Data',
    text: 'Break down customer counts by gender.',
  },
  {
    category: 'Data',
    text: 'Which 5 pincodes have the most senior citizens?',
  },
];

@Component({
  selector: 'app-message-list',
  imports: [MatButtonModule, MatCardModule, MatChipsModule, MatIconModule, AssistantMessageComponent],
  templateUrl: './message-list.html',
  styleUrl: './message-list.scss',
})
export class MessageListComponent {
  readonly messages = input<ChatMessage[]>([]);
  readonly loading = input<boolean>(false);
  readonly error = input<string | null>(null);
  readonly selectedCitation = input<Citation | null>(null);
  readonly sessionId = input<string>('');

  readonly selectExample = output<string>();
  readonly selectCitation = output<Citation>();
  readonly retryMessage = output<string>();

  protected readonly examples = CHAT_EXAMPLES;
  protected readonly lastUserMessage = computed(() => {
    const list = this.messages();
    for (let i = list.length - 1; i >= 0; i--) {
      if (list[i].role === 'user' && list[i].content.trim()) {
        return list[i].content;
      }
    }
    return '';
  });
  private readonly scrollContainer = viewChild<ElementRef<HTMLDivElement>>('scrollContainer');

  constructor() {
    effect(() => {
      // Track reactive dependencies so the list scrolls as turns arrive.
      this.messages();
      this.loading();
      this.error();

      const el = this.scrollContainer()?.nativeElement;
      if (el) {
        queueMicrotask(() => {
          el.scrollTop = el.scrollHeight;
        });
      }
    });
  }

  protected onRetryAssistant(index: number, fallbackQuestion?: string): void {
    const list = this.messages();
    for (let i = index - 1; i >= 0; i--) {
      if (list[i].role === 'user' && list[i].content.trim()) {
        this.retryMessage.emit(list[i].content);
        return;
      }
    }
    if (fallbackQuestion?.trim()) {
      this.retryMessage.emit(fallbackQuestion.trim());
    }
  }
}

