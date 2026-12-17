// Component displaying tabular SQL query results with CSV export support.
import { Component, computed, effect, inject, input, viewChild } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatPaginator, MatPaginatorModule } from '@angular/material/paginator';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';

import { downloadCsv, toCsv } from '../../utils/csv-export';

@Component({
  selector: 'app-results-table',
  imports: [
    MatButtonModule,
    MatCardModule,
    MatIconModule,
    MatPaginatorModule,
    MatProgressBarModule,
    MatSnackBarModule,
    MatTableModule,
  ],
  templateUrl: './results-table.html',
  styleUrl: './results-table.scss',
})
export class ResultsTableComponent {
  private readonly snackBar = inject(MatSnackBar);

  readonly columns = input<string[]>([]);
  readonly rows = input<unknown[][]>([]);
  readonly rowCount = input<number>(0);
  readonly maxRowsCap = input<number>(500);
  readonly loading = input<boolean>(false);
  readonly error = input<string | null>(null);

  protected readonly dataSource = new MatTableDataSource<Record<string, unknown>>([]);
  private readonly paginator = viewChild<MatPaginator>(MatPaginator);

  protected readonly isTruncated = computed(() => this.rowCount() >= this.maxRowsCap());
  protected readonly canExport = computed(
    () => !this.loading() && this.columns().length > 0 && this.rows().length > 0
  );

  protected readonly tableRecords = computed<Record<string, unknown>[]>(() => {
    const cols = this.columns();
    return this.rows().map((row) => {
      const record: Record<string, unknown> = {};
      cols.forEach((col, idx) => {
        record[col] = row[idx] ?? null;
      });
      return record;
    });
  });

  constructor() {
    effect(() => {
      this.dataSource.data = this.tableRecords();
      const paginatorInstance = this.paginator();
      if (paginatorInstance) {
        this.dataSource.paginator = paginatorInstance;
        paginatorInstance.firstPage();
      }
    });
  }

  protected formatCell(value: unknown): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return String(value);
  }

  protected exportCsv(): void {
    const cols = this.columns();
    const allRows = this.rows();
    if (cols.length === 0 || allRows.length === 0) {
      return;
    }

    const csv = toCsv(cols, allRows);
    const filename = this.buildFilename(new Date());
    downloadCsv(filename, csv);

    const exportedCount = allRows.length;
    this.snackBar.open(
      `Exported ${exportedCount} ${exportedCount === 1 ? 'row' : 'rows'}`,
      'Dismiss',
      { duration: 3000 }
    );
  }

  private buildFilename(now: Date): string {
    const pad = (n: number): string => String(n).padStart(2, '0');
    const yyyy = now.getFullYear();
    const mm = pad(now.getMonth() + 1);
    const dd = pad(now.getDate());
    const hh = pad(now.getHours());
    const min = pad(now.getMinutes());
    return `nl2sql_results_${yyyy}-${mm}-${dd}_${hh}${min}.csv`;
  }
}
