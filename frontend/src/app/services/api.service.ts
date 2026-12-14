import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { AskResponse } from '../models/api.models';

@Injectable({
  providedIn: 'root',
})
export class ApiService {
  private readonly http = inject(HttpClient);

  ask(question: string): Observable<AskResponse> {
    return this.http.post<AskResponse>('/api/ask', { question });
  }

  getSchema(): Observable<{ schema_text: string }> {
    return this.http.get<{ schema_text: string }>('/api/schema');
  }

  health(): Observable<{ status: string }> {
    return this.http.get<{ status: string }>('/api/health');
  }
}

