export type Modality = "pdf" | "docx" | "image" | "audio";
export interface Source { source: string; page?: number; type: Modality; score: number; text: string; start_time?: number; end_time?: number; bbox?: [number,number,number,number]; chunk_id?: string; doc_id?: string }
export interface QueryResponse { answer: string; sources: Source[]; timings: { retrieval_s: number; llm_s: number }; prompt_tokens: number; completion_tokens: number; llm_unavailable?: boolean; insufficient?: boolean }
export interface Task { id: string; name: string; status: "queued"|"running"|"done"|"failed"; detail?: string }
