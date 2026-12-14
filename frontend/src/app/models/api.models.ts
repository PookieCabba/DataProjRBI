export interface ChartSpec {
  chart: 'bar' | 'line' | 'pie' | 'none';
  x?: string;
  y?: string;
  title?: string;
}

export interface ChartPayload {
  spec: ChartSpec;
  figure: {
    data: unknown[];
    layout: Record<string, unknown>;
  };
}

export interface AskResponse {
  question: string;
  sql: string | null;
  columns: string[];
  rows: unknown[][];
  row_count: number;
  explanation: string | null;
  chart: ChartPayload | null;
  attempts: string[];
  error: string | null;
}

