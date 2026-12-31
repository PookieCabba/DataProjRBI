// Angular HTTP service communicating with FastAPI chat, query, and schema endpoints.
import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, finalize } from 'rxjs';

import {
  AskResponse,
  ChatResetResponse,
  ChatResponse,
  ModelsResponse,
  SaveToWikiResponse,
  UsageResponse,
} from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class ApiService {
  private readonly http = inject(HttpClient);

  /** Goes up by 1 after every question, so the usage bar knows when to refresh. */
  readonly questionsDone = signal<number>(0);

  /** The model the user picked, or "auto" to let the backend choose for each step. */
  readonly model = signal<string>('auto');

  ask(question: string): Observable<AskResponse> {
    return this.http
      .post<AskResponse>('/api/ask', { question, model: this.model() })
      .pipe(finalize(() => this.questionsDone.update((n) => n + 1)));
  }

  chat(sessionId: string, message: string): Observable<ChatResponse> {
    return this.http
      .post<ChatResponse>('/api/chat', {
        session_id: sessionId,
        message,
        model: this.model(),
      })
      .pipe(finalize(() => this.questionsDone.update((n) => n + 1)));
  }

  resetChat(sessionId: string): Observable<ChatResetResponse> {
    return this.http.post<ChatResetResponse>('/api/chat/reset', {
      session_id: sessionId,
    });
  }

  saveToWiki(sessionId: string, question: string): Observable<SaveToWikiResponse> {
    return this.http.post<SaveToWikiResponse>('/api/wiki/save', {
      session_id: sessionId,
      question,
    });
  }

  getSchema(): Observable<{ schema_text: string }> {
    return this.http.get<{ schema_text: string }>('/api/schema');
  }

  getUsage(): Observable<UsageResponse> {
    return this.http.get<UsageResponse>('/api/usage');
  }

  getModels(): Observable<ModelsResponse> {
    return this.http.get<ModelsResponse>('/api/models');
  }

  health(): Observable<{ status: string }> {
    return this.http.get<{ status: string }>('/api/health');
  }
}

