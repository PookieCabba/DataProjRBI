// Toolbar list for choosing the AI model. Hidden when the backend offers no choice.
import { Component, inject, signal } from '@angular/core';

import { ModelOption } from '../../models/api.models';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-model-picker',
  templateUrl: './model-picker.html',
  styleUrl: './model-picker.scss',
})
export class ModelPickerComponent {
  protected readonly api = inject(ApiService);
  protected readonly models = signal<ModelOption[]>([]);

  constructor() {
    this.api.getModels().subscribe({
      next: (res) => this.models.set(res.models),
      error: () => this.models.set([]),
    });
  }

  protected pick(event: Event): void {
    this.api.model.set((event.target as HTMLSelectElement).value);
  }
}
