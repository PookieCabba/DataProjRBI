// Helper utility to serialize query result tables and trigger CSV downloads.
const FORMULA_PREFIX_RE = /^[=+\-@]/;
const PLAIN_NUMBER_RE = /^[+-]?\d+(\.\d+)?$/;

function formatCell(value: unknown): string {
  if (value === null || value === undefined) {
    return '';
  }

  let text = String(value);

  if (
    typeof value !== 'number' &&
    FORMULA_PREFIX_RE.test(text) &&
    !PLAIN_NUMBER_RE.test(text)
  ) {
    text = `'${text}`;
  }

  if (/[",\r\n]/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`;
  }

  return text;
}

export function toCsv(columns: string[], rows: unknown[][]): string {
  const headerLine = columns.map((col) => formatCell(col)).join(',');
  const dataLines = rows.map((row) =>
    columns.map((_, idx) => formatCell(row[idx] ?? null)).join(',')
  );
  return [headerLine, ...dataLines].join('\r\n');
}

export function downloadCsv(filename: string, csv: string): void {
  const blob = new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.style.display = 'none';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

