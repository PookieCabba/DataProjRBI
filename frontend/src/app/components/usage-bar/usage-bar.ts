// Toolbar panel showing the AI calls and tokens left for each AI service.
import { DecimalPipe } from '@angular/common';
import { Component, effect, inject, signal } from '@angular/core';

import { ServiceUsage } from '../../models/api.models';
import { ApiService } from '../../services/api.service';

const SERVICE_NAMES: Record<string, string> = {
  groq: 'Groq',
  nvidia: 'NVIDIA',
  gemini: 'Gemini',
  'gemini-flash': 'Gemini Flash',
  'gemini-lite': 'Gemini Flash-Lite',
};

@Component({
  selector: 'app-usage-bar',
  imports: [DecimalPipe],
  templateUrl: './usage-bar.html',
  styleUrl: './usage-bar.scss',
})
export class UsageBarComponent {
  private readonly api = inject(ApiService);

  protected readonly services = signal<ServiceUsage[]>([]);

  constructor() {
    effect(() => {
      this.api.questionsDone();
      this.load();
    });
  }

  protected label(name: string): string {
    return SERVICE_NAMES[name] ?? name;
  }

  private load(): void {
    this.api.getUsage().subscribe({
      next: (res) => this.services.set(res.services),
      error: () => this.services.set([]),
    });
  }
}
