// Angular HTTP service communicating with FastAPI chat, query, and schema endpoints.
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import {
  AskResponse,
  ChatResetResponse,
  ChatResponse,
  SaveToWikiResponse,
} from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class ApiService {
  private readonly http = inject(HttpClient);

  ask(question: string): Observable<AskResponse> {
    return this.http.post<AskResponse>('/api/ask', { question });
  }

  chat(sessionId: string, message: string): Observable<ChatResponse> {
    return this.http.post<ChatResponse>('/api/chat', {
      session_id: sessionId,
      message,
    });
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

  health(): Observable<{ status: string }> {
    return this.http.get<{ status: string }>('/api/health');
  }
}

