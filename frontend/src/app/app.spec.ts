import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { App } from './app';

describe('App', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('should create the app and render Ask and Chat tabs', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    httpMock.expectOne('/api/models').flush({ models: [] });
    httpMock.expectOne('/api/usage').flush({ services: [] });
    httpMock.expectOne('/api/health').flush({ status: 'ok' });
    httpMock.expectOne('/api/schema').flush({ schema_text: 'TABLE customers (id TEXT)' });

    await fixture.whenStable();
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('.app-title')?.textContent).toContain('NL to SQL Analytics');
    const tabLabels = Array.from(compiled.querySelectorAll('.mdc-tab__text-label')).map((el) =>
      el.textContent?.trim()
    );
    expect(tabLabels).toEqual(['Ask', 'Chat']);
  });
});
