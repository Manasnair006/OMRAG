import { useEffect, useState } from "react";
import {
  Activity,
  Cpu,
  Database,
  FileText,
  HardDrive,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Upload,
  MessageSquare,
} from "lucide-react";
import { getStatus, getTasks, listFiles } from "../api/client";
import type { DocumentItem, SystemStatus, Task } from "../api/types";
import { useUI } from "../store/uiStore";
import { ModalityBadge } from "../components/ui";

export function DashboardPage() {
  const go = useUI((s) => s.go);
  const openSource = useUI((s) => s.openSource);
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [files, setFiles] = useState<DocumentItem[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [s, f, t] = await Promise.all([getStatus(), listFiles(), getTasks()]);
      setStatus(s);
      setFiles(f);
      setTasks(t);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const indexedCount = files.filter((f) => f.status === "indexed").length;
  const failedCount = files.filter((f) => f.status === "failed").length;

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold">System Dashboard</h1>
            <p className="text-sm text-text-muted">
              Local hardware, offline guard, index health, and recent ingestion activity.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => go("upload")}
              className="flex items-center gap-1.5 rounded-ctl bg-primary px-3 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover"
            >
              <Upload size={15} />
              Upload files
            </button>
            <button
              onClick={() => go("chat")}
              className="flex items-center gap-1.5 rounded-ctl border border-border bg-surface px-3 py-2 text-sm font-semibold hover:bg-surface-2"
            >
              <MessageSquare size={15} />
              Ask AI
            </button>
            <button
              onClick={load}
              disabled={loading}
              aria-label="Refresh dashboard"
              className="rounded-ctl border border-border bg-surface p-2 text-text-muted hover:bg-surface-2"
            >
              <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
            </button>
          </div>
        </div>

        {error && (
          <div className="card border-danger/40 bg-danger/10 p-4 text-sm text-danger">{error}</div>
        )}

        {status?.missing_models && status.missing_models.length > 0 && (
          <div className="card border-warning/40 bg-warning/10 p-4 text-sm">
            <div className="font-bold text-warning">Missing model files</div>
            <ul className="mt-1 list-disc pl-5 font-mono text-xs text-text-muted">
              {status.missing_models.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
          </div>
        )}

        {status && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="card p-4">
              <div className="flex items-center justify-between text-xs font-semibold text-text-muted">
                <span>OFFLINE GUARD</span>
                {status.offline_ok ? (
                  <ShieldCheck size={16} className="text-success" />
                ) : (
                  <ShieldAlert size={16} className="text-danger" />
                )}
              </div>
              <div className="mt-2 text-xl font-extrabold">
                {status.offline_ok ? "Verified Offline" : `${status.violations.length} Violations`}
              </div>
              <div className="mt-1 text-xs text-text-muted">
                {status.offline_ok
                  ? "Zero outbound DNS or TCP connections"
                  : status.violations[0]}
              </div>
            </div>

            <div className="card p-4">
              <div className="flex items-center justify-between text-xs font-semibold text-text-muted">
                <span>LOCAL LLM</span>
                <Cpu size={16} className={status.llm_reachable ? "text-success" : "text-warning"} />
              </div>
              <div className="mt-2 text-xl font-extrabold">
                {status.llm_reachable ? "Reachable" : "Unavailable"}
              </div>
              <div className="mt-1 text-xs text-text-muted">
                {status.loaded_models.length} local model(s) loaded in RAM
              </div>
            </div>

            <div className="card p-4">
              <div className="flex items-center justify-between text-xs font-semibold text-text-muted">
                <span>MEMORY (RAM)</span>
                <Activity size={16} className="text-primary" />
              </div>
              <div className="mt-2 font-mono text-xl font-extrabold">
                {status.ram.process_mb} MB
              </div>
              <div className="mt-1 text-xs text-text-muted">
                System {status.ram.system_used_pct}% of{" "}
                {(status.ram.system_total_mb / 1024).toFixed(1)} GB
              </div>
            </div>

            <div className="card p-4">
              <div className="flex items-center justify-between text-xs font-semibold text-text-muted">
                <span>VECTOR INDEX</span>
                <Database size={16} className="text-accent" />
              </div>
              <div className="mt-2 font-mono text-xl font-extrabold">
                {status.index.chunks} chunks
              </div>
              <div className="mt-1 text-xs text-text-muted">
                {status.index.text_vectors} text · {status.index.image_vectors} images ·{" "}
                {status.index.size_mb} MB
              </div>
            </div>
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="card p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-bold">
                <FileText size={16} className="text-primary" />
                Library Summary ({files.length} files)
              </h2>
              <button
                onClick={() => go("library")}
                className="text-xs font-semibold text-primary hover:underline"
              >
                Open library
              </button>
            </div>
            <div className="mb-3 flex gap-3 text-xs">
              <span className="rounded-full bg-success/15 px-2.5 py-0.5 font-semibold text-success">
                {indexedCount} indexed
              </span>
              <span className="rounded-full bg-surface-2 px-2.5 py-0.5 font-semibold text-text-muted">
                {status?.queue_depth ?? 0} queued
              </span>
              {failedCount > 0 && (
                <span className="rounded-full bg-danger/15 px-2.5 py-0.5 font-semibold text-danger">
                  {failedCount} failed
                </span>
              )}
            </div>
            {files.length === 0 ? (
              <p className="text-sm text-text-muted">
                No documents uploaded yet. Upload PDFs, Word docs, images, or audio recordings.
              </p>
            ) : (
              <ul className="divide-y divide-border text-sm">
                {files.slice(0, 6).map((f) => (
                  <li key={f.doc_id} className="flex items-center gap-2 py-2">
                    <button
                      onClick={() => openSource({ docId: f.doc_id })}
                      className="truncate font-semibold hover:text-primary"
                    >
                      {f.file_name}
                    </button>
                    <ModalityBadge type={f.modality} />
                    <span className="ml-auto font-mono text-xs text-text-muted">{f.status}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="card p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-bold">
                <HardDrive size={16} className="text-primary" />
                Loaded Models & Recent Tasks
              </h2>
            </div>
            {status && status.loaded_models.length > 0 && (
              <div className="mb-4 flex flex-wrap gap-2">
                {status.loaded_models.map((m) => (
                  <span
                    key={m.name}
                    className="rounded-ctl border border-border bg-surface-2 px-2.5 py-1 font-mono text-xs"
                  >
                    {m.name} ({m.group}) · idle {m.idle_s}s
                  </span>
                ))}
              </div>
            )}
            {tasks.length === 0 ? (
              <p className="text-sm text-text-muted">No recent ingestion jobs.</p>
            ) : (
              <ul className="divide-y divide-border text-sm">
                {tasks.slice(0, 6).map((t) => (
                  <li key={t.id} className="flex items-center justify-between gap-2 py-2">
                    <span className="truncate font-medium">{t.name}</span>
                    <span className="shrink-0 font-mono text-xs text-text-muted">
                      {t.status}
                      {t.detail ? ` · ${t.detail}` : ""}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
