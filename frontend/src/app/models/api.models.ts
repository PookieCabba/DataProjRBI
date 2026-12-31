// TypeScript interfaces for backend chat, query, citation, and schema API payloads.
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
  models_used?: string[];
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

export interface Citation {
  para_path: string;
  pages: string;
  excerpt: string;
}

export interface HybridRule {
  para_path: string;
  pages?: string;
  statement: string;
  parameters?: Record<string, unknown>;
}

export type ChatRoute = 'rules' | 'data' | 'both' | 'smalltalk' | 'out_of_scope' | string;

export interface AgentStep {
  action: string;
  input: string;
  outcome: string;
  status: 'ok' | 'sent_back';
  // Who did the step, when several agents worked together.
  agent?: string;
}

export interface ChatResponse {
  models_used?: string[];
  route: ChatRoute;
  standalone_question: string;
  answer: string;
  coverage: 'full' | 'partial' | 'none' | 'error' | string;
  reason: string;
  citations: Citation[];
  sql: string | null;
  columns: string[];
  rows: unknown[][];
  row_count: number;
  chart: ChartPayload | null;
  attempts: string[];
  error: string | null;
  disclaimer: string;
  rules?: HybridRule[];
  data_question?: string | null;
  assumptions?: string[];
  missing_data?: string[];
  can_save_to_wiki?: boolean;
  steps?: AgentStep[];
}

export interface SaveToWikiResponse {
  status: 'saved' | 'already_saved';
  path: string;
  title: string;
}

export interface ServiceUsage {
  name: string;
  in_use: boolean;
  calls_left: number | null;
  calls_limit: number | null;
  tokens_left: number | null;
  tokens_limit: number | null;
  calls_made: number;
  tokens_used: number;
}

export interface UsageResponse {
  services: ServiceUsage[];
}

export interface ModelOption {
  name: string;
  label: string;
}

export interface ModelsResponse {
  models: ModelOption[];
}

export interface ChatResetResponse {
  status: string;
  session_id: string;
  cleared: boolean;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  response?: ChatResponse;
}

