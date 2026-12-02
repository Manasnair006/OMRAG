import { useAuth } from "../store/authStore";
import type {
  AdminUserRow,
  AppSettings,
  AuditLogRow,
  DocumentItem,
  DocxTextResponse,
  EvalResults,
  HistoryItem,
  ImageSearchResult,
  LoginResponse,
  QueryFilters,
  QueryResponse,
  Role,
  Source,
  SourceDetail,
  SummarizeResponse,
  SystemStatus,
  Task,
  TranscriptResponse,
  UploadResponse,
  UserInfo,
} from "./types";

export const BASE_URL = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function captureRefreshedToken(res: Response) {
  const refreshed = res.headers.get("X-Refreshed-Token");
  if (refreshed) {
    useAuth.getState().setToken(refreshed);
  }
}

async function parseError(res: Response): Promise<ApiError> {
  let code = `http_${res.status}`;
  let message = `Request failed (${res.status})`;
  try {
    const body = await res.json();
    if (body?.error?.message) {
      code = body.error.code || code;
      message = body.error.message;
    } else if (body?.detail) {
      message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    }
  } catch {
    /* keep fallback */
  }
  return new ApiError(res.status, code, message);
}

interface RequestOpts extends RequestInit {
  skipAuthRedirect?: boolean;
}

async function apiFetch<T>(path: string, opts: RequestOpts = {}): Promise<T> {
  const { skipAuthRedirect, headers: customHeaders, ...rest } = opts;
  const token = useAuth.getState().token;
  const headers = new Headers(customHeaders);
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (rest.body && !(rest.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${BASE_URL}${path}`, { ...rest, headers });
  captureRefreshedToken(res);

  if (res.status === 401 && !skipAuthRedirect) {
    const err = await parseError(res);
    useAuth.getState().expireSession(err.message);
    throw err;
  }
  if (!res.ok) {
    throw await parseError(res);
  }
  return res.json() as Promise<T>;
}

export function mediaUrl(path: string): string {
  const token = useAuth.getState().token;
  if (!token) return `${BASE_URL}${path}`;
  const sep = path.includes("?") ? "&" : "?";
  return `${BASE_URL}${path}${sep}token=${encodeURIComponent(token)}`;
}

// ---------------- Auth
export async function login(username: string, password: string): Promise<LoginResponse> {
  return apiFetch<LoginResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
    skipAuthRedirect: true,
  });
}

export async function logout(): Promise<void> {
  try {
    await apiFetch<{ ok: boolean }>("/api/auth/logout", { method: "POST", skipAuthRedirect: true });
  } finally {
    useAuth.getState().setSession(null, null);
  }
}

export async function getMe(skipAuthRedirect = false): Promise<UserInfo> {
  return apiFetch<UserInfo>("/api/auth/me", { skipAuthRedirect });
}

// ---------------- Query & Streaming
export async function streamQuery(
  params: {
    question: string;
    k?: number;
    filters?: QueryFilters;
    session_id?: string;
  },
  callbacks: {
    onSources?: (sources: Source[]) => void;
    onToken?: (token: string) => void;
    signal?: AbortSignal;
  }
): Promise<QueryResponse> {
  const token = useAuth.getState().token;
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${BASE_URL}/api/query/stream`, {
    method: "POST",
    headers,
    body: JSON.stringify(params),
    signal: callbacks.signal,
  });
  captureRefreshedToken(res);

  if (res.status === 401) {
    const err = await parseError(res);
    useAuth.getState().expireSession(err.message);
    throw err;
  }
  if (!res.ok || !res.body) {
    throw await parseError(res);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let sources: Source[] = [];
  const state: { done: Omit<QueryResponse, "sources"> | null } = { done: null };

  const processBlock = (block: string) => {
    const lines = block.split(/\r?\n/);
    let eventName = "message";
    const dataLines: string[] = [];
    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (!dataLines.length) return;
    const rawData = dataLines.join("\n");
    const parsed = JSON.parse(rawData);

    if (eventName === "sources") {
      sources = parsed.sources ?? [];
      callbacks.onSources?.(sources);
    } else if (eventName === "token") {
      if (typeof parsed.t === "string") {
        callbacks.onToken?.(parsed.t);
      }
    } else if (eventName === "done") {
      state.done = parsed as Omit<QueryResponse, "sources">;
    } else if (eventName === "error") {
      throw new ApiError(500, "stream_error", parsed.message || "Streaming query failed.");
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx: number;
    while ((idx = buffer.search(/\r?\n\r?\n/)) !== -1) {
      const match = buffer.match(/\r?\n\r?\n/)!;
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx + match[0].length);
      if (block.trim()) processBlock(block);
    }
  }
  if (buffer.trim()) {
    processBlock(buffer);
  }

  if (!state.done) {
    throw new ApiError(500, "incomplete_stream", "Stream ended before completion.");
  }

  return {
    ...state.done,
    sources,
  };
}

export const getHistory = (all = false, limit = 100) =>
  apiFetch<HistoryItem[]>(`/api/history?all=${all}&limit=${limit}`);

export const deleteHistory = (qid: string) =>
  apiFetch<{ ok: boolean }>(`/api/history/${qid}`, { method: "DELETE" });

// ---------------- Files & Library
export const uploadFiles = (files: File[]) => {
  const fd = new FormData();
  for (const f of files) fd.append("files", f);
  return apiFetch<UploadResponse>("/api/files", { method: "POST", body: fd });
};

export const listFiles = () => apiFetch<DocumentItem[]>("/api/files");
export const getFile = (docId: string) => apiFetch<DocumentItem>(`/api/files/${docId}`);
export const deleteFile = (docId: string) =>
  apiFetch<{ ok: boolean }>(`/api/files/${docId}`, { method: "DELETE" });
export const reindexFile = (docId: string) =>
  apiFetch<{ ok: boolean; status: string }>(`/api/files/${docId}/reindex`, { method: "POST" });
export const retryFile = (docId: string) =>
  apiFetch<{ ok: boolean; status: string }>(`/api/files/${docId}/retry`, { method: "POST" });
export const summarizeFile = (docId: string) =>
  apiFetch<SummarizeResponse>(`/api/files/${docId}/summarize`, { method: "POST" });
export const getTranscript = (docId: string) =>
  apiFetch<TranscriptResponse>(`/api/files/${docId}/transcript`);
export const getDocxText = (docId: string) =>
  apiFetch<DocxTextResponse>(`/api/files/${docId}/text`);

export const reindexAll = () =>
  apiFetch<{ ok: boolean; queued: number }>("/api/library/reindex-all", { method: "POST" });
export const exportLibrary = (path: string) =>
  apiFetch<{ path: string; size_mb: number; originals: number }>("/api/library/export", {
    method: "POST",
    body: JSON.stringify({ path }),
  });
export const restoreLibrary = (path: string) =>
  apiFetch<{ ok: boolean; validated: boolean; originals: number; message: string }>(
    "/api/library/restore",
    { method: "POST", body: JSON.stringify({ path }) }
  );

// ---------------- Tasks, Sources, Images, Status
export const getTasks = () => apiFetch<Task[]>("/api/tasks");
export const getSource = (chunkId: string) => apiFetch<SourceDetail>(`/api/sources/${chunkId}`);
export const searchImages = (query: string, k = 8) =>
  apiFetch<{ results: ImageSearchResult[] }>("/api/images/search", {
    method: "POST",
    body: JSON.stringify({ query, k }),
  });
export const getStatus = () => apiFetch<SystemStatus>("/api/status");

// ---------------- Evaluation
export const runEvaluation = (opts: { path?: string; with_answers?: boolean } = {}) =>
  apiFetch<{ run_id: string; status: string }>("/api/eval/run", {
    method: "POST",
    body: JSON.stringify(opts),
  });
export const getEvalResults = () => apiFetch<EvalResults>("/api/eval/results");
export const labelEvalQuestion = (body: {
  question: string;
  faithful?: number | null;
  citation_correct?: number | null;
}) =>
  apiFetch<{ ok: boolean; faithfulness: number | null; citation_correctness: number | null; labelled: number }>(
    "/api/eval/label",
    { method: "POST", body: JSON.stringify(body) }
  );

// ---------------- Settings, Users, Logs
export const getSettings = () => apiFetch<AppSettings>("/api/settings");
export const updateSettings = (patch: Record<string, string | number | boolean>) =>
  apiFetch<AppSettings>("/api/settings", { method: "PUT", body: JSON.stringify(patch) });

export const listUsers = () => apiFetch<AdminUserRow[]>("/api/users");
export const createUser = (body: {
  username: string;
  password: string;
  role: Role;
  is_evaluator: boolean;
}) => apiFetch<{ user_id: string; username: string; role: Role }>("/api/users", {
  method: "POST",
  body: JSON.stringify(body),
});
export const patchUser = (
  uid: string,
  body: { password?: string; role?: Role; is_evaluator?: boolean; active?: boolean }
) => apiFetch<{ ok: boolean }>(`/api/users/${uid}`, { method: "PATCH", body: JSON.stringify(body) });
export const deleteUser = (uid: string) =>
  apiFetch<{ ok: boolean }>(`/api/users/${uid}`, { method: "DELETE" });

export const getLogs = (params: {
  action?: string;
  username?: string;
  date_from?: string;
  date_to?: string;
  limit?: number;
} = {}) => {
  const sp = new URLSearchParams();
  if (params.action) sp.set("action", params.action);
  if (params.username) sp.set("username", params.username);
  if (params.date_from) sp.set("date_from", params.date_from);
  if (params.date_to) sp.set("date_to", params.date_to);
  if (params.limit) sp.set("limit", String(params.limit));
  const qs = sp.toString();
  return apiFetch<AuditLogRow[]>(`/api/logs${qs ? `?${qs}` : ""}`);
};

export async function downloadLogsCsv(params: {
  action?: string;
  username?: string;
  date_from?: string;
  date_to?: string;
  limit?: number;
} = {}): Promise<void> {
  const sp = new URLSearchParams({ format: "csv" });
  if (params.action) sp.set("action", params.action);
  if (params.username) sp.set("username", params.username);
  if (params.date_from) sp.set("date_from", params.date_from);
  if (params.date_to) sp.set("date_to", params.date_to);
  if (params.limit) sp.set("limit", String(params.limit));

  const token = useAuth.getState().token;
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${BASE_URL}/api/logs?${sp.toString()}`, { headers });
  captureRefreshedToken(res);
  if (res.status === 401) {
    const err = await parseError(res);
    useAuth.getState().expireSession(err.message);
    throw err;
  }
  if (!res.ok) throw await parseError(res);

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "audit_log.csv";
  a.click();
  URL.revokeObjectURL(url);
}
