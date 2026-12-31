import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ChatResponse } from '../../models/api.models';
import { ChatPageComponent } from './chat-page';

describe('ChatPageComponent', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ChatPageComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('shows 4 example chips (2 Rules, 2 Data) when empty', () => {
    const fixture = TestBed.createComponent(ChatPageComponent);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const chips = el.querySelectorAll('.example-chip');
    expect(chips.length).toBe(4);
    const text = el.textContent ?? '';
    expect(text).toContain('Rules');
    expect(text).toContain('Data');
  });

  it('sends message on Enter, opens source panel on citation click, and resets on New chat', () => {
    const fixture = TestBed.createComponent(ChatPageComponent);
    fixture.componentRef.setInput('sessionId', 'test-session-123');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const textarea = el.querySelector('textarea') as HTMLTextAreaElement;
    textarea.value = 'What are PEP KYC rules?';
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    // Shift+Enter should not send
    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', shiftKey: true }));
    httpMock.expectNone('/api/chat');

    // Enter without Shift sends
    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', shiftKey: false }));
    fixture.detectChanges();

    const req = httpMock.expectOne('/api/chat');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      session_id: 'test-session-123',
      message: 'What are PEP KYC rules?',
      model: 'auto',
    });

    const mockResponse: ChatResponse = {
      route: 'rules',
      standalone_question: 'What are PEP KYC rules?',
      answer: 'Enhanced due diligence is required for PEPs.',
      coverage: 'partial',
      reason: 'ok',
      citations: [
        {
          para_path: '42(1)',
          pages: '42',
          excerpt: 'Politically Exposed Persons require senior management approval.',
        },
      ],
      sql: null,
      columns: [],
      rows: [],
      row_count: 0,
      chart: null,
      attempts: [],
      error: null,
      disclaimer: 'AI-generated; verify against the source Directions',
    };
    req.flush(mockResponse);
    fixture.detectChanges();

    const text = el.textContent ?? '';
    expect(text).toContain('Rules');
    expect(text).toContain('Enhanced due diligence is required for PEPs.');
    expect(text).toContain('Para 42(1), p. 42');
    expect(text).toContain('Partial coverage');
    expect(text).toContain('AI-generated; verify against the source Directions');

    // Click source chip to open side panel with excerpt
    const sourceChip = el.querySelector('.source-chip') as HTMLElement;
    sourceChip.click();
    fixture.detectChanges();

    const panel = el.querySelector('app-source-panel') as HTMLElement;
    expect(panel.textContent).toContain(
      'Politically Exposed Persons require senior management approval.'
    );

    // Click New chat button
    const newChatBtn = el.querySelector('.new-chat-btn') as HTMLButtonElement;
    newChatBtn.click();
    fixture.detectChanges();

    const resetReq = httpMock.expectOne('/api/chat/reset');
    expect(resetReq.request.method).toBe('POST');
    expect(resetReq.request.body).toEqual({ session_id: 'test-session-123' });
    resetReq.flush({ status: 'ok', session_id: 'test-session-123', cleared: true });
    fixture.detectChanges();

    expect(el.querySelectorAll('.example-chip').length).toBe(4);
  });

  it('shows error card when /api/chat fails', () => {
    const fixture = TestBed.createComponent(ChatPageComponent);
    fixture.componentRef.setInput('sessionId', 'test-session-err');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const firstExample = el.querySelector('.example-chip') as HTMLElement;
    firstExample.click();
    fixture.detectChanges();

    const req = httpMock.expectOne('/api/chat');
    req.flush({ detail: 'Rate limit exceeded' }, { status: 429, statusText: 'Too Many Requests' });
    fixture.detectChanges();

    expect(el.querySelector('.error-card')?.textContent).toContain('Rate limit exceeded');
  });

  it('resends the same message when clicking Try again on a coverage=error response', () => {
    const fixture = TestBed.createComponent(ChatPageComponent);
    fixture.componentRef.setInput('sessionId', 'test-session-retry');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const firstExample = el.querySelector('.example-chip') as HTMLElement;
    const expectedMessage = 'What are the KYC requirements for Politically Exposed Persons (PEPs)?';
    firstExample.click();
    fixture.detectChanges();

    const req1 = httpMock.expectOne('/api/chat');
    req1.flush({
      route: 'rules',
      standalone_question: expectedMessage,
      answer: 'The AI service is busy right now. Please try again in a minute.',
      coverage: 'error',
      reason: 'rate_limited',
      citations: [],
      sql: null,
      columns: [],
      rows: [],
      row_count: 0,
      chart: null,
      attempts: [],
      error: 'The AI service is busy right now. Please try again in a minute.',
      disclaimer: 'AI-generated; verify against the source Directions',
    });
    fixture.detectChanges();

    const retryBtn = el.querySelector('.retry-btn') as HTMLButtonElement;
    expect(retryBtn).toBeTruthy();
    retryBtn.click();
    fixture.detectChanges();

    const req2 = httpMock.expectOne('/api/chat');
    expect(req2.request.body.message).toBe(expectedMessage);
    req2.flush({
      route: 'rules',
      standalone_question: expectedMessage,
      answer: 'Recovered answer.',
      coverage: 'full',
      reason: 'ok',
      citations: [],
      sql: null,
      columns: [],
      rows: [],
      row_count: 0,
      chart: null,
      attempts: [],
      error: null,
      disclaimer: 'AI-generated; verify against the source Directions',
    });
    fixture.detectChanges();

    expect(el.textContent).toContain('Recovered answer.');
  });
});

