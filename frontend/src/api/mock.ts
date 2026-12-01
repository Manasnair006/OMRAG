import type { QueryResponse, Task } from "./types";
export const mockResponse = (q: string): QueryResponse => ({
  answer: `Based on the indexed material, the shipment was logged on 14 March [1]. The intercepted call mentions the same date and a revised location [2]. The scanned manifest corroborates the quantity [3].`,
  sources: [
    { source: "report_q1.pdf", type: "pdf", page: 12, score: 0.91, chunk_id: "c-101", text: "The shipment was logged at the northern depot on 14 March, with the manifest signed by two officers." },
    { source: "call_0314.mp3", type: "audio", start_time: 83.4, end_time: 97.2, score: 0.84, chunk_id: "c-212", text: "We moved it on the fourteenth, the location changed to the depot." },
    { source: "manifest.png", type: "image", score: 0.72, bbox: [40,60,300,180], chunk_id: "c-330", text: "Qty 240 units. Depot N. Date 14/03." },
  ],
  timings: { retrieval_s: 0.42, llm_s: 3.8 }, prompt_tokens: 1184 + q.length, completion_tokens: 96,
});
export const mockTasks: Task[] = [
  { id: "1", name: "report_q1.pdf", status: "done", detail: "212 chunks" },
  { id: "2", name: "call_0314.mp3", status: "running", detail: "ASR 60%" },
  { id: "3", name: "scan_07.png", status: "failed", detail: "OCR engine not loaded" },
  { id: "4", name: "notes.docx", status: "queued" },
];
