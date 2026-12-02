import { useEffect, useState } from "react";
import { Check, FlaskConical, Play, RefreshCw, X } from "lucide-react";
import { ApiError, getEvalResults, labelEvalQuestion, runEvaluation } from "../api/client";
import type { EvalResults } from "../api/types";

export function EvaluationPage() {
  const [data, setData] = useState<EvalResults | null>(null);
  const [evalPath, setEvalPath] = useState("");
  const [withAnswers, setWithAnswers] = useState(false);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const r = await getEvalResults();
      setData(r);
      return r;
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to load evaluation results.");
      return null;
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let on = true;
    let timer: number | undefined;
    const poll = async () => {
      const r = await load();
      if (!on) return;
      if (r?.status === "running") {
        timer = window.setTimeout(poll, 1500);
      }
    };
    poll();
    return () => {
      on = false;
      if (timer) clearTimeout(timer);
    };
  }, []);

  async function onRun() {
    setStarting(true);
    setError(null);
    try {
      await runEvaluation({
        path: evalPath.trim() || undefined,
        with_answers: withAnswers,
      });
      await load();
      const timer = window.setInterval(async () => {
        const r = await load();
        if (!r || r.status !== "running") clearInterval(timer);
      }, 1500);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to start evaluation.");
    } finally {
      setStarting(false);
    }
  }

  async function onLabel(
    question: string,
    patch: { faithful?: number | null; citation_correct?: number | null }
  ) {
    setError(null);
    try {
      await labelEvalQuestion({ question, ...patch });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to save label.");
    }
  }

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold">Evaluation Suite</h1>
            <p className="text-sm text-text-muted">
              Retrieval ablation (dense, BM25, hybrid), latency, OCR/ASR accuracy, and human faithfulness labels.
            </p>
          </div>
          <button
            onClick={load}
            className="rounded-ctl border border-border bg-surface p-2 text-text-muted hover:bg-surface-2"
            aria-label="Refresh evaluation results"
          >
            <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
          </button>
        </div>

        {error && (
          <div className="card border-danger/40 bg-danger/10 p-3 text-sm text-danger">{error}</div>
        )}

        <div className="card flex flex-wrap items-center gap-3 p-4">
          <input
            value={evalPath}
            onChange={(e) => setEvalPath(e.target.value)}
            placeholder="Optional eval_set.json / CSV path (default: ./data/eval/eval_set.json)"
            className="min-w-[260px] flex-1 rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm font-mono"
          />
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={withAnswers}
              onChange={(e) => setWithAnswers(e.target.checked)}
            />
            Generate LLM answers
          </label>
          <button
            onClick={onRun}
            disabled={starting || data?.status === "running"}
            className="flex items-center gap-1.5 rounded-ctl bg-primary px-4 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover disabled:opacity-50"
          >
            <Play size={14} />
            {data?.status === "running" ? "Running…" : "Run Evaluation"}
          </button>
        </div>

        {data && (
          <div className="flex items-center gap-3 text-sm">
            <span className="font-semibold">Status:</span>
            <span className="rounded-full bg-surface-2 px-3 py-0.5 font-mono text-xs font-semibold">
              {data.status}
            </span>
            {data.progress && <span className="font-mono text-xs text-text-muted">{data.progress}</span>}
            {data.error && <span className="text-xs text-danger">{data.error}</span>}
          </div>
        )}

        {data?.cards && data.cards.length > 0 && (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {data.cards.map((c) => (
              <div key={c.key} className="card p-4">
                <div className="flex items-center justify-between text-xs font-semibold text-text-muted">
                  <span>{c.label}</span>
                  {c.pass === true && <Check size={15} className="text-success" />}
                  {c.pass === false && <X size={15} className="text-danger" />}
                </div>
                <div className="mt-2 font-mono text-xl font-extrabold">
                  {c.value != null ? `${c.value}${c.unit ? ` ${c.unit}` : ""}` : "—"}
                </div>
                <div className="mt-1 font-mono text-xs text-text-muted">
                  Target: {c.target}
                  {c.unit ? ` ${c.unit}` : ""}
                </div>
              </div>
            ))}
          </div>
        )}

        {data?.ablation && data.ablation.length > 0 && (
          <div className="card overflow-x-auto p-4">
            <h2 className="mb-3 flex items-center gap-2 text-base font-bold">
              <FlaskConical size={16} className="text-primary" />
              Retrieval Ablation
            </h2>
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border text-xs uppercase text-text-muted">
                <tr>
                  <th className="py-2 pr-4">Mode</th>
                  <th className="py-2 pr-4">Recall@5</th>
                  <th className="py-2 pr-4">Recall@10</th>
                  <th className="py-2">MRR</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border font-mono text-xs">
                {data.ablation.map((row) => (
                  <tr key={row.mode}>
                    <td className="py-2 pr-4 font-sans font-semibold">{row.mode}</td>
                    <td className="py-2 pr-4">{row.recall_at_5}</td>
                    <td className="py-2 pr-4">{row.recall_at_10}</td>
                    <td className="py-2">{row.mrr}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data?.questions && data.questions.length > 0 && (
          <div className="card overflow-x-auto p-4">
            <h2 className="mb-3 text-base font-bold">
              Per-Question Results ({data.questions.length})
            </h2>
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border text-xs uppercase text-text-muted">
                <tr>
                  <th className="py-2 pr-3">Question</th>
                  <th className="py-2 pr-3">Expected</th>
                  <th className="py-2 pr-3">Hit@5</th>
                  <th className="py-2 pr-3">Rank</th>
                  <th className="py-2 pr-3">Top Source</th>
                  <th className="py-2">Label</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border text-xs">
                {data.questions.map((q, i) => (
                  <tr key={i} className="align-top">
                    <td className="py-2.5 pr-3">
                      <div className="font-semibold text-text">{q.question}</div>
                      {q.answer && (
                        <div className="mt-1 text-text-muted">{q.answer}</div>
                      )}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-text-muted">
                      {q.expected_file} {q.expected}
                    </td>
                    <td className="py-2.5 pr-3">
                      <span
                        className={`rounded-full px-2 py-0.5 font-mono font-semibold ${
                          q.hit ? "bg-success/15 text-success" : "bg-danger/15 text-danger"
                        }`}
                      >
                        {q.hit ? "HIT" : "MISS"}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 font-mono">{q.rank ?? "—"}</td>
                    <td className="py-2.5 pr-3 font-mono text-text-muted">
                      {q.top_source ?? "—"}
                    </td>
                    <td className="py-2.5">
                      <div className="flex flex-wrap gap-1">
                        <button
                          onClick={() => onLabel(q.question, { faithful: 1 })}
                          className="rounded border border-border px-1.5 py-0.5 hover:bg-success/15"
                        >
                          Faithful ✓
                        </button>
                        <button
                          onClick={() => onLabel(q.question, { faithful: 0 })}
                          className="rounded border border-border px-1.5 py-0.5 hover:bg-danger/15"
                        >
                          ✗
                        </button>
                        <button
                          onClick={() => onLabel(q.question, { citation_correct: 1 })}
                          className="rounded border border-border px-1.5 py-0.5 hover:bg-success/15"
                        >
                          Cite ✓
                        </button>
                        <button
                          onClick={() => onLabel(q.question, { citation_correct: 0 })}
                          className="rounded border border-border px-1.5 py-0.5 hover:bg-danger/15"
                        >
                          ✗
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
