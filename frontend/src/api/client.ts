import type { QueryResponse, Task } from "./types";
import { mockResponse, mockTasks } from "./mock";
export const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
export type Result<T> = T & { sample?: boolean };
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));
async function streamText(text: string, onToken: (t: string) => void, signal: AbortSignal, ms: number) {
  for (const w of text.split(/(\s+)/)) { if (signal.aborted) throw new DOMException("aborted", "AbortError"); onToken(w); await sleep(ms); }
}
export async function query(question: string, k: number, filters: string[], onToken: (t: string) => void, signal: AbortSignal): Promise<Result<QueryResponse>> {
  try {
    const r = await fetch(`${BASE_URL}/api/query`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, k, filters }), signal });
    if (!r.ok) throw new Error(String(r.status));
    const data: QueryResponse = await r.json();
    await streamText(data.answer, onToken, signal, 8);
    return data;
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    const data = mockResponse(question);
    await streamText(data.answer, onToken, signal, 25);
    return { ...data, sample: true };
  }
}
export async function getTasks(): Promise<Result<{ tasks: Task[] }>> {
  try { const r = await fetch(`${BASE_URL}/api/tasks`); if (!r.ok) throw 0; return { tasks: await r.json() }; }
  catch { return { tasks: mockTasks, sample: true }; }
}
