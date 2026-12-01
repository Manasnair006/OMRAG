import { useEffect, useRef, useState } from "react";
import { Send, Square, Copy, RefreshCw, Info, AlertTriangle } from "lucide-react";
import { useChats, type Msg } from "../store/chatStore";
import { query } from "../api/client";
import { parseCitations } from "../utils/citations";
import { CitationChip, Rings, Sparkles } from "./ui";
import { Evidence } from "./Evidence";

function Assistant({ m, q }: { m: Msg; q: string }) {
  const [flash, setFlash] = useState<number | null>(null);
  const jump = (n: number) => { document.getElementById(`ev-${n}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" }); setFlash(null); requestAnimationFrame(() => setFlash(n)); };
  const r = m.res;
  if (r?.insufficient) return <div className="card flex gap-3 p-4" role="status"><Info className="text-primary" /><div><b>No supporting evidence found</b><p className="text-sm text-text-muted">The indexed files don’t contain enough to answer this. Try rephrasing or widening the filters.</p></div></div>;
  return <div className="card p-4">
    {r?.llm_unavailable && <div className="mb-3 flex items-center gap-2 rounded-ctl bg-warning/15 px-3 py-2 text-sm font-semibold" role="alert"><AlertTriangle size={16} />LLM unavailable, showing retrieved passages</div>}
    <p className={`leading-relaxed ${m.streaming ? "caret" : ""}`}>{parseCitations(m.text).map((p, i) => p.kind === "text" ? <span key={i}>{p.text}</span> : <CitationChip key={i} n={p.n} onClick={() => jump(p.n)} />)}</p>
    {r && <>
      <Evidence sources={r.sources} question={q} flash={flash} />
      <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-border pt-2 font-mono text-xs text-text-muted">
        <span>search {r.timings.retrieval_s}s</span><span>llm {r.timings.llm_s}s</span><span>prompt {r.prompt_tokens} tok</span><span>completion {r.completion_tokens} tok</span>
        {m.sample && <span className="rounded-full bg-surface-2 px-2 py-0.5 font-sans font-semibold">sample data</span>}
        <button className="ml-auto flex items-center gap-1 font-sans font-semibold text-primary" onClick={() => navigator.clipboard?.writeText(m.text)}><Copy size={12} />Copy</button>
        <button className="flex items-center gap-1 font-sans font-semibold text-primary"><RefreshCw size={12} />Regenerate</button></div></>}
  </div>;
}

export function ChatPanel() {
  const { chats, activeId, newChat, update } = useChats();
  const chat = chats.find(c => c.id === activeId);
  const [text, setText] = useState(""); const [k, setK] = useState(5); const [busy, setBusy] = useState(false);
  const abort = useRef<AbortController | null>(null); const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [chat?.msgs]);

  async function send() {
    const question = text.trim(); if (!question || busy) return;
    const id = activeId ?? newChat(); setText(""); setBusy(true);
    const aid = crypto.randomUUID(); const ac = (abort.current = new AbortController());
    update(id, c => ({ ...c, title: c.msgs.length ? c.title : question.slice(0, 40), msgs: [...c.msgs, { id: crypto.randomUUID(), role: "user", text: question }, { id: aid, role: "assistant", text: "", streaming: true }] }));
    const patch = (f: (m: Msg) => Partial<Msg>) => update(id, c => ({ ...c, msgs: c.msgs.map(m => m.id === aid ? { ...m, ...f(m) } : m) }));
    try {
      const res = await query(question, k, [], t => patch(m => ({ text: m.text + t })), ac.signal);
      patch(() => ({ res, sample: res.sample, streaming: false }));
    } catch { patch(() => ({ streaming: false })); } finally { setBusy(false); }
  }
  const prevQ = (i: number) => chat?.msgs[i - 1]?.text ?? "";

  return <div className="flex h-full flex-col">
    <div className="relative flex-1 overflow-y-auto px-6 py-4" aria-live="polite">
      {!chat?.msgs.length ? <div className="relative flex h-full flex-col items-center justify-center text-center"><Rings /><Sparkles />
        <h1 className="relative mt-2 text-2xl font-extrabold">Ask across your documents, images and recordings</h1>
        <p className="relative mt-1 text-text-muted">Every answer links back to the exact page, region or timestamp.</p></div>
        : <div className="mx-auto flex max-w-3xl flex-col gap-4">{chat.msgs.map((m, i) => m.role === "user"
          ? <div key={m.id} className="ml-auto max-w-[80%] rounded-card bg-primary px-4 py-2 text-on-primary">{m.text}</div>
          : <Assistant key={m.id} m={m} q={prevQ(i)} />)}<div ref={end} /></div>}
    </div>
    <div className="border-t border-border bg-surface p-3">
      <div className="mx-auto max-w-3xl">
        <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
          {["All", "PDF", "DOCX", "Images", "Audio"].map((f, i) => <button key={f} aria-pressed={i === 0} className={`rounded-full border px-3 py-1 ${i === 0 ? "border-primary bg-primary-soft text-primary" : "border-border text-text-muted"}`}>{f}</button>)}
          <label className="ml-auto flex items-center gap-1 text-text-muted">k<select value={k} onChange={e => setK(+e.target.value)} className="rounded-ctl border border-border bg-surface px-1 py-0.5 font-mono">{[3, 5, 8, 10].map(n => <option key={n}>{n}</option>)}</select></label></div>
        <div className="flex items-end gap-2">
          <textarea aria-label="Ask a question" rows={1} value={text} onChange={e => setText(e.target.value)} placeholder="Ask a question about your files"
            onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
            className="max-h-40 min-h-[44px] flex-1 resize-none rounded-ctl border border-border bg-bg px-3 py-2.5 [field-sizing:content]" />
          {busy ? <button onClick={() => abort.current?.abort()} aria-label="Stop" className="rounded-ctl bg-deep p-3 text-white"><Square size={18} /></button>
            : <button onClick={send} disabled={!text.trim()} aria-label="Ask" className="flex items-center gap-1 rounded-ctl bg-accent px-4 py-3 font-semibold text-white disabled:opacity-50"><Send size={16} />Ask</button>}
        </div></div></div></div>;
}
