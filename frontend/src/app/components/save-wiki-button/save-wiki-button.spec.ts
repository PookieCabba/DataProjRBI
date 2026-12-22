// Angular unit test spec file for SaveWikiButtonComponent.
import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Observable, of, throwError } from 'rxjs';

import { SaveToWikiResponse } from '../../models/api.models';
import { ApiService } from '../../services/api.service';
import { SaveWikiButtonComponent } from './save-wiki-button';

describe('SaveWikiButtonComponent', () => {
  let calls: string[][];

  function render(result: Observable<SaveToWikiResponse>): ComponentFixture<SaveWikiButtonComponent> {
    calls = [];
    const api = {
      saveToWiki: (sessionId: string, question: string) => {
        calls.push([sessionId, question]);
        return result;
      },
    };
    TestBed.configureTestingModule({
      imports: [SaveWikiButtonComponent],
      providers: [{ provide: ApiService, useValue: api }],
    });
    const fixture = TestBed.createComponent(SaveWikiButtonComponent);
    fixture.componentRef.setInput('sessionId', 's1');
    fixture.componentRef.setInput('question', 'What is KYC?');
    fixture.detectChanges();
    (fixture.nativeElement as HTMLElement).querySelector('button')!.click();
    fixture.detectChanges();
    return fixture;
  }

  it('sends the session and question, then shows Saved to wiki', () => {
    const fixture = render(of({ status: 'saved', path: 'answers/x.md', title: 'x' }));
    const el = fixture.nativeElement as HTMLElement;
    expect(calls).toEqual([['s1', 'What is KYC?']]);
    expect(el.textContent).toContain('Saved to wiki');
    expect(el.querySelector('button')).toBeNull();
  });

  it('shows the server message and keeps the button when saving fails', () => {
    const error = new HttpErrorResponse({ status: 404, error: { detail: 'Ask again.' } });
    const fixture = render(throwError(() => error));
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Ask again.');
    expect(el.querySelector('button')).not.toBeNull();
  });
});
