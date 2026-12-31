// Angular unit test spec file for UsageBarComponent.
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ApiService } from '../../services/api.service';
import { UsageBarComponent } from './usage-bar';

const GROQ = {
  name: 'groq',
  in_use: true,
  calls_left: 84,
  calls_limit: 100,
  tokens_left: 7200,
  tokens_limit: 8000,
  calls_made: 3,
  tokens_used: 4100,
};
const NVIDIA = {
  name: 'nvidia',
  in_use: false,
  calls_left: null,
  calls_limit: null,
  tokens_left: null,
  tokens_limit: null,
  calls_made: 0,
  tokens_used: 0,
};

describe('UsageBarComponent', () => {
  it('shows what is left and refreshes after a question', () => {
    TestBed.configureTestingModule({
      imports: [UsageBarComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(UsageBarComponent);
    const lines = (): string[] =>
      Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('.usage-line')).map((el) =>
        (el.textContent ?? '').replace(/\s+/g, ' ').trim()
      );

    fixture.detectChanges();
    httpMock.expectOne('/api/usage').flush({ services: [GROQ, NVIDIA] });
    fixture.detectChanges();
    expect(lines()[0]).toContain('Groq (in use)');
    expect(lines()[0]).toContain('84 of 100 calls left today');
    expect(lines()[0]).toContain('7,200 of 8,000 tokens left this minute');
    expect(lines()[0]).toContain('used 3 calls, 4,100 tokens');
    expect(lines()[1]).toContain('not used yet');

    TestBed.inject(ApiService).chat('s', 'hello').subscribe();
    httpMock.expectOne('/api/chat').flush({});
    fixture.detectChanges();
    httpMock.expectOne('/api/usage').flush({ services: [{ ...GROQ, calls_left: 82 }, NVIDIA] });
    fixture.detectChanges();
    expect(lines()[0]).toContain('82 of 100 calls left today');
    httpMock.verify();
  });
});
