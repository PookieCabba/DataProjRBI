// Component displaying the introspected database schema reference.
import { Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';

@Component({
  selector: 'app-schema-panel',
  imports: [MatButtonModule, MatIconModule, MatProgressBarModule],
  templateUrl: './schema-panel.html',
  styleUrl: './schema-panel.scss',
})
export class SchemaPanelComponent {
  readonly schemaText = input<string>('');
  readonly loading = input<boolean>(false);
  readonly error = input<string | null>(null);

  readonly refresh = output<void>();
}

