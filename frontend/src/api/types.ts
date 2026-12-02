export type Modality = "pdf" | "docx" | "image" | "audio";
export type Role = "analyst" | "admin";
export type DocStatus = "queued" | "processing" | "indexed" | "failed";

export interface UserInfo {
  user_id: string;
  username: string;
  role: Role;
  is_evaluator: boolean;
}

export interface LoginResponse {
  token: string;
  role: Role;
  expires_in: number;
}

export interface Source {
  source: string;
  page?: number | null;
  type: Modality;
  score: number;
  text: string;
  start_time?: number | null;
  end_time?: number | null;
  bbox?: number[] | null;
  chunk_id?: string | null;
  doc_id?: string | null;
}

export interface QueryFilters {
  file_types?: Modality[];
  doc_ids?: string[];
  date_from?: string;
  date_to?: string;
}

export interface QueryResponse {
  answer: string;
  sources: Source[];
  timings: { retrieval_s: number; llm_s: number };
  prompt_tokens: number;
  completion_tokens: number;
  llm_unavailable?: boolean;
  insufficient_evidence?: boolean;
  uncited?: boolean;
  session_id?: string;
  query_id?: string;
}

export interface HistoryItem {
  id: string;
  session_id: string;
  question: string;
  answer: string | null;
  created_at: string;
  insufficient: number;
  uncited: number;
  sources: Source[];
}

export interface Task {
  id: string;
  name: string;
  status: "queued" | "running" | "done" | "failed";
  detail?: string | null;
}

export interface UploadResultItem {
  file_name: string;
  status: "queued" | "duplicate" | "rejected";
  doc_id?: string;
  error?: { code: string; message: string };
}

export interface UploadResponse {
  results: UploadResultItem[];
}

export interface DocumentItem {
  id: string;
  doc_id: string;
  file_name: string;
  file_type: string;
  modality: Modality;
  size: number;
  status: DocStatus;
  page_count?: number | null;
  duration_s?: number | null;
  uploaded_by?: string | null;
  uploaded_at: string;
  error?: string | null;
  chunk_count?: number;
}

export interface TranscriptResponse {
  language: string | null;
  full_text: string;
  segments: Array<{ start: number; end: number; text: string }>;
}

export interface DocxTextResponse {
  pages: Array<{ page: number; text: string }>;
}

export interface SummarizeResponse {
  doc_id?: string;
  summary: string;
  parts: number;
}

export interface SourceDetail {
  chunk_id: string;
  doc_id: string;
  source: string;
  type: Modality;
  text: string;
  page?: number | null;
  start_time?: number | null;
  end_time?: number | null;
  bbox?: number[] | null;
  position: number;
  document: {
    doc_id: string;
    file_name: string;
    file_type: string;
    page_count?: number | null;
    duration_s?: number | null;
    raw_url: string;
  };
}

export interface ImageSearchResult {
  doc_id: string;
  source: string;
  type: "image";
  score: number;
  raw_url: string;
}

export interface SystemStatus {
  loaded_models: Array<{ name: string; group: string; in_use: boolean; idle_s: number }>;
  ram: { process_mb: number; system_used_pct: number; system_total_mb: number };
  index: { chunks: number; text_vectors: number; image_vectors: number; size_mb: number };
  queue_depth: number;
  llm_reachable: boolean;
  offline_ok: boolean;
  violations: string[];
  missing_models: string[];
}

export interface EvalCard {
  key: string;
  label: string;
  value: number | null;
  target: number;
  unit: string;
  pass: boolean | null;
}

export interface EvalAblationRow {
  mode: string;
  recall_at_5: number;
  recall_at_10: number;
  mrr: number;
}

export interface EvalQuestionRow {
  question: string;
  expected_file: string;
  expected: string;
  modality?: string | null;
  cross_modal: boolean;
  hit: boolean;
  rank: number | null;
  top_source: string | null;
  answer?: string;
  cited?: string[];
  insufficient?: boolean;
  answer_error?: string;
}

export interface EvalResults {
  status: "idle" | "running" | "done" | "failed";
  progress: string;
  run_id?: string;
  questions_total?: number;
  finished_at?: string;
  error?: string;
  cards?: EvalCard[];
  ablation?: EvalAblationRow[];
  questions?: EvalQuestionRow[];
  metrics?: Record<string, any>;
}

export interface AdminUserRow {
  user_id: string;
  username: string;
  role: Role;
  is_evaluator: number | boolean;
  active: number | boolean;
  created_at: string;
}

export interface AuditLogRow {
  log_id: number;
  user_id: string | null;
  username: string | null;
  action: string;
  target: string | null;
  detail: string | null;
  timestamp: string;
}

export type AppSettings = Record<string, string | number | boolean> & { note?: string };
