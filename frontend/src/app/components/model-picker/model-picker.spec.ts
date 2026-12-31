// Angular unit test spec file for ModelPickerComponent.
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ApiService } from '../../services/api.service';
import { ModelPickerComponent } from './model-picker';

describe('ModelPickerComponent', () => {
  function create(models: { name: string; label: string }[]) {
    TestBed.configureTestingModule({
      imports: [ModelPickerComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ModelPickerComponent);
    httpMock.expectOne('/api/models').flush({ models });
    fixture.detectChanges();
    return { httpMock, select: (fixture.nativeElement as HTMLElement).querySelector('select') };
  }

  it('sends the picked model with the next question', () => {
    const { httpMock, select } = create([{ name: 'gemini-flash', label: 'Gemini 3.8 Flash' }]);
    const api = TestBed.inject(ApiService);
    expect(select?.value).toBe('auto');

    api.chat('s', 'hello').subscribe();
    expect(httpMock.expectOne('/api/chat').request.body.model).toBe('auto');

    select!.value = 'gemini-flash';
    select!.dispatchEvent(new Event('change'));
    api.chat('s', 'hello').subscribe();
    expect(httpMock.expectOne('/api/chat').request.body.model).toBe('gemini-flash');
  });

  it('is hidden when there is nothing to choose', () => {
    expect(create([]).select).toBeNull();
  });
});
