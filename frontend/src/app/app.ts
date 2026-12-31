// Root Angular application component hosting the chat and analytics workspace.
import { Component, OnInit, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatDividerModule } from '@angular/material/divider';
import { MatIconModule } from '@angular/material/icon';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatTabsModule } from '@angular/material/tabs';
import { MatToolbarModule } from '@angular/material/toolbar';

import { AnswerPanelComponent } from './components/answer-panel/answer-panel';
import { ChartViewComponent } from './components/chart-view/chart-view';
import { ChatPageComponent } from './components/chat-page/chat-page';
import { HistorySidebarComponent } from './components/history-sidebar/history-sidebar';
import { QuestionFormComponent } from './components/question-form/question-form';
import { ResultsTableComponent } from './components/results-table/results-table';
import { SchemaPanelComponent } from './components/schema-panel/schema-panel';
import { SqlPanelComponent } from './components/sql-panel/sql-panel';
import { ModelPickerComponent } from './components/model-picker/model-picker';
import { UsageBarComponent } from './components/usage-bar/usage-bar';
import { AskResponse } from './models/api.models';
import { ApiService } from './services/api.service';

function createSessionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `session-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

@Component({
  imports: [
    MatButtonModule,
    MatCardModule,
    MatDividerModule,
    MatIconModule,
    MatSidenavModule,
    MatTabsModule,
    MatToolbarModule,
    QuestionFormComponent,
    AnswerPanelComponent,
    ChartViewComponent,
    ResultsTableComponent,
    SqlPanelComponent,
    HistorySidebarComponent,
    SchemaPanelComponent,
    ChatPageComponent,
    ModelPickerComponent,
    UsageBarComponent,
  ],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App implements OnInit {
  private readonly api = inject(ApiService);

  protected readonly chatSessionId = createSessionId();
  protected readonly selectedTabIndex = signal<number>(0);

  protected readonly backendConnected = signal<boolean | null>(null);
  protected readonly sidebarOpen = signal<boolean>(true);

  protected readonly loading = signal<boolean>(false);
  protected readonly result = signal<AskResponse | null>(null);
  protected readonly askError = signal<string | null>(null);
  protected readonly selectedQuestion = signal<string>('');

  protected readonly history = signal<string[]>([]);

  protected readonly schemaText = signal<string>('');
  protected readonly schemaLoading = signal<boolean>(false);
  protected readonly schemaError = signal<string | null>(null);

  ngOnInit(): void {
    this.checkHealth();
    this.loadSchema();
  }

  protected toggleSidebar(): void {
    this.sidebarOpen.update((open) => !open);
  }

  protected checkHealth(): void {
    this.api.health().subscribe({
      next: () => this.backendConnected.set(true),
      error: () => this.backendConnected.set(false),
    });
  }

  protected loadSchema(): void {
    this.schemaLoading.set(true);
    this.schemaError.set(null);
    this.api.getSchema().subscribe({
      next: (res) => {
        this.schemaText.set(res.schema_text);
        this.schemaLoading.set(false);
      },
      error: () => {
        this.schemaError.set('Unable to load database schema.');
        this.schemaLoading.set(false);
      },
    });
  }

  protected onAsk(question: string): void {
    this.selectedQuestion.set(question);
    this.loading.set(true);
    this.askError.set(null);
    this.result.set(null);

    this.history.update((items) => {
      const filtered = items.filter((q) => q !== question);
      return [question, ...filtered];
    });

    this.api.ask(question).subscribe({
      next: (res) => {
        this.loading.set(false);
        if (res.error) {
          this.askError.set(res.error);
          this.result.set(null);
        } else {
          this.result.set(res);
        }
      },
      error: (err: { error?: { detail?: string }; message?: string }) => {
        this.loading.set(false);
        const detail = err?.error?.detail;
        this.askError.set(
          typeof detail === 'string'
            ? detail
            : 'Could not reach the analytics backend. Please verify the API server is running.'
        );
      },
    });
  }
}
