import { useEffect, useState } from "react";
import {
  Archive,
  Eye,
  FileText,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import {
  ApiError,
  deleteFile,
  exportLibrary,
  listFiles,
  reindexAll,
  reindexFile,
  restoreLibrary,
  retryFile,
  summarizeFile,
} from "../api/client";
import type { DocumentItem, Modality } from "../api/types";
import { useAuth } from "../store/authStore";
import { useUI } from "../store/uiStore";
import { ModalityBadge } from "../components/ui";
import { fmtTime } from "../utils/citations";

const fmtBytes = (n: number) =>
  n < 1024 ? `${n} B` : n < 1024 * 1024 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(1)} MB`;

export function LibraryPage() {
  const user = useAuth((s) => s.user);
  const isAdmin = user?.role === "admin";
  const go = useUI((s) => s.go);
  const openSource = useUI((s) => s.openSource);

  const [files, setFiles] = useState<DocumentItem[]>([]);
  const [search, setSearch] = useState("");
  const [mod, setMod] = useState<Modality | "all">("all");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [summaryModal, setSummaryModal] = useState<{
    name: string;
    summary: string;
    parts: number;
  } | null>(null);
  const [backupPath, setBackupPath] = useState("./data/backups");
  const [restorePath, setRestorePath] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const data = await listFiles();
      setFiles(data);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to load files.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (!files.some((f) => f.status === "queued" || f.status === "processing")) return;
    const t = window.setTimeout(load, 2500);
    return () => clearTimeout(t);
  }, [files]);

  const filtered = files.filter((f) => {
    if (mod !== "all" && f.modality !== mod) return false;
    if (search && !f.file_name.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  async function onSummarize(f: DocumentItem) {
    setBusyId(f.doc_id);
    setError(null);
    try {
      const r = await summarizeFile(f.doc_id);
      setSummaryModal({ name: f.file_name, summary: r.summary, parts: r.parts });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not summarize document.");
    } finally {
      setBusyId(null);
    }
  }

  async function onRetry(f: DocumentItem) {
    setBusyId(f.doc_id);
    setError(null);
    try {
      await retryFile(f.doc_id);
      setNotice(`Queued retry for ${f.file_name}.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Retry failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function onReindex(f: DocumentItem) {
    setBusyId(f.doc_id);
    setError(null);
    try {
      await reindexFile(f.doc_id);
      setNotice(`Re-indexing ${f.file_name}.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Re-index failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function onDelete(f: DocumentItem) {
    if (!confirm(`Delete "${f.file_name}" and all its indexed chunks?`)) return;
    setBusyId(f.doc_id);
    setError(null);
    try {
      await deleteFile(f.doc_id);
      setNotice(`Deleted ${f.file_name}.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Delete failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function onReindexAll() {
    if (!confirm("Re-index all documents in the library?")) return;
    setError(null);
    try {
      const r = await reindexAll();
      setNotice(`Queued ${r.queued} document(s) for re-indexing.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Reindex-all failed.");
    }
  }

  async function onExport() {
    setError(null);
    try {
      const r = await exportLibrary(backupPath.trim());
      setNotice(`Exported backup (${r.originals} originals, ${r.size_mb} MB) to ${r.path}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Export failed.");
    }
  }

  async function onRestore() {
    if (!restorePath.trim()) return;
    setError(null);
    try {
      const r = await restoreLibrary(restorePath.trim());
      setNotice(r.message);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Restore failed.");
    }
  }

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mx-auto max-w-6xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold">Document Library</h1>
            <p className="text-sm text-text-muted">
              Browse indexed documents, inspect raw files, summarize, or manage re-indexing.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => go("upload")}
              className="flex items-center gap-1.5 rounded-ctl bg-primary px-3 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover"
            >
              <Upload size={15} />
              Upload
            </button>
            <button
              onClick={load}
              className="rounded-ctl border border-border bg-surface p-2 text-text-muted hover:bg-surface-2"
              aria-label="Refresh library"
            >
              <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
            </button>
          </div>
        </div>

        {notice && (
          <div className="card border-success/40 bg-success/10 p-3 text-sm text-success">{notice}</div>
        )}
        {error && (
          <div className="card border-danger/40 bg-danger/10 p-3 text-sm text-danger">{error}</div>
        )}

        <div className="card flex flex-wrap items-center gap-3 p-3">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by filename…"
            className="min-w-[200px] flex-1 rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm"
          />
          <div className="flex flex-wrap gap-1.5">
            {(["all", "pdf", "docx", "image", "audio"] as const).map((m) => (
              <button
                key={m}
                onClick={() => setMod(m)}
                className={`rounded-full border px-3 py-1 text-xs font-semibold uppercase ${
                  mod === m
                    ? "border-primary bg-primary-soft text-primary"
                    : "border-border text-text-muted"
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        </div>

        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-surface-2 text-xs uppercase text-text-muted">
              <tr>
                <th className="px-4 py-3">File</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Size</th>
                <th className="px-4 py-3">Details</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-text-muted">
                    {loading ? "Loading library…" : "No matching documents found."}
                  </td>
                </tr>
              ) : (
                filtered.map((f) => (
                  <tr key={f.doc_id} className="hover:bg-surface-2/50">
                    <td className="px-4 py-3 font-semibold">
                      <button
                        onClick={() => openSource({ docId: f.doc_id })}
                        className="flex items-center gap-2 text-left hover:text-primary"
                      >
                        <FileText size={15} className="shrink-0 text-text-muted" />
                        <span className="max-w-xs truncate">{f.file_name}</span>
                      </button>
                      {f.error && <div className="mt-0.5 text-xs text-danger">{f.error}</div>}
                    </td>
                    <td className="px-4 py-3">
                      <ModalityBadge type={f.modality} />
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-text-muted">
                      {fmtBytes(f.size)}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-text-muted">
                      {f.chunk_count ?? 0} chunks
                      {f.page_count ? ` · ${f.page_count}p` : ""}
                      {f.duration_s ? ` · ${fmtTime(f.duration_s)}` : ""}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-mono text-xs font-semibold ${
                          f.status === "indexed"
                            ? "bg-success/15 text-success"
                            : f.status === "failed"
                            ? "bg-danger/15 text-danger"
                            : f.status === "processing"
                            ? "bg-primary-soft text-primary"
                            : "bg-surface-2 text-text-muted"
                        }`}
                      >
                        {f.status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-1.5">
                        <button
                          onClick={() => openSource({ docId: f.doc_id })}
                          title="Inspect file"
                          className="rounded-ctl border border-border p-1.5 text-text-muted hover:bg-surface-2 hover:text-text"
                        >
                          <Eye size={14} />
                        </button>
                        {f.status === "indexed" && (
                          <button
                            onClick={() => onSummarize(f)}
                            disabled={busyId === f.doc_id}
                            title="Summarize with local LLM"
                            className="rounded-ctl border border-border p-1.5 text-primary hover:bg-primary-soft disabled:opacity-50"
                          >
                            <Sparkles size={14} />
                          </button>
                        )}
                        {f.status === "failed" && (
                          <button
                            onClick={() => onRetry(f)}
                            disabled={busyId === f.doc_id}
                            title="Retry ingestion"
                            className="rounded-ctl border border-border p-1.5 text-warning hover:bg-warning/15"
                          >
                            <RotateCcw size={14} />
                          </button>
                        )}
                        {isAdmin && (
                          <>
                            <button
                              onClick={() => onReindex(f)}
                              disabled={busyId === f.doc_id || f.status === "processing"}
                              title="Re-index document"
                              className="rounded-ctl border border-border p-1.5 text-text-muted hover:bg-surface-2"
                            >
                              <RefreshCw size={14} />
                            </button>
                            <button
                              onClick={() => onDelete(f)}
                              disabled={busyId === f.doc_id || f.status === "processing"}
                              title="Delete document"
                              className="rounded-ctl border border-border p-1.5 text-danger hover:bg-danger/10"
                            >
                              <Trash2 size={14} />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {isAdmin && (
          <div className="card space-y-4 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="flex items-center gap-2 text-base font-bold">
                <Archive size={16} className="text-primary" />
                Admin Library Maintenance & Backup
              </h2>
              <button
                onClick={onReindexAll}
                className="rounded-ctl border border-border bg-surface-2 px-3 py-1.5 text-xs font-semibold hover:bg-primary-soft hover:text-primary"
              >
                Reindex All Documents
              </button>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="flex gap-2">
                <input
                  value={backupPath}
                  onChange={(e) => setBackupPath(e.target.value)}
                  placeholder="Export folder or .zip path"
                  className="flex-1 rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm font-mono"
                />
                <button
                  onClick={onExport}
                  className="rounded-ctl bg-primary px-3 py-1.5 text-xs font-semibold text-on-primary"
                >
                  Export Backup
                </button>
              </div>
              <div className="flex gap-2">
                <input
                  value={restorePath}
                  onChange={(e) => setRestorePath(e.target.value)}
                  placeholder="Path to backup .zip to stage restore"
                  className="flex-1 rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm font-mono"
                />
                <button
                  onClick={onRestore}
                  className="rounded-ctl border border-border bg-surface-2 px-3 py-1.5 text-xs font-semibold hover:bg-warning/15"
                >
                  Stage Restore
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {summaryModal && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        >
          <div className="card max-h-[80vh] w-full max-w-2xl overflow-y-auto p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-lg font-extrabold">{summaryModal.name}</h3>
                <p className="text-xs text-text-muted">
                  Map-reduce local summary ({summaryModal.parts} part(s))
                </p>
              </div>
              <button
                onClick={() => setSummaryModal(null)}
                aria-label="Close summary"
                className="rounded-ctl p-1 hover:bg-surface-2"
              >
                <X size={18} />
              </button>
            </div>
            <div className="mt-4 whitespace-pre-wrap text-sm leading-relaxed">
              {summaryModal.summary}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
