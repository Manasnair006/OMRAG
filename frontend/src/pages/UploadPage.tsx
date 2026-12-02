import { useEffect, useRef, useState, type DragEvent } from "react";
import { UploadCloud, CheckCircle2, AlertCircle, CopyCheck, RotateCcw } from "lucide-react";
import { ApiError, getTasks, retryFile, uploadFiles } from "../api/client";
import type { Task, UploadResultItem } from "../api/types";
import { useUI } from "../store/uiStore";

const ACCEPT = ".pdf,.doc,.docx,.jpg,.jpeg,.png,.wav,.mp3,.m4a";

export function UploadPage() {
  const go = useUI((s) => s.go);
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [results, setResults] = useState<UploadResultItem[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadTasks = async () => {
    try {
      const rows = await getTasks();
      setTasks(rows);
      return rows;
    } catch {
      return [];
    }
  };

  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    const poll = async () => {
      const rows = await loadTasks();
      if (!active) return;
      if (rows.some((t) => t.status === "queued" || t.status === "running")) {
        timer = window.setTimeout(poll, 1500);
      }
    };
    poll();
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [results]);

  async function handleFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    setError(null);
    try {
      const res = await uploadFiles(Array.from(fileList));
      setResults(res.results);
      await loadTasks();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Upload failed.");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    handleFiles(e.dataTransfer.files);
  };

  const badge = (s: UploadResultItem["status"]) => {
    if (s === "queued") return "bg-primary-soft text-primary";
    if (s === "duplicate") return "bg-surface-2 text-text-muted";
    return "bg-danger/15 text-danger";
  };

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-2xl font-extrabold">Upload Files</h1>
            <p className="text-sm text-text-muted">
              Supported: PDF, DOC/DOCX, PNG/JPG images, and WAV/MP3/M4A audio recordings.
            </p>
          </div>
          <button
            onClick={() => go("library")}
            className="rounded-ctl border border-border bg-surface px-3 py-2 text-sm font-semibold hover:bg-surface-2"
          >
            View Library
          </button>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
          }}
          className={`card flex cursor-pointer flex-col items-center justify-center border-2 border-dashed p-10 text-center transition ${
            dragging ? "border-primary bg-primary-soft/40" : "border-border hover:border-primary"
          }`}
        >
          <UploadCloud size={36} className="text-primary" />
          <p className="mt-3 text-base font-bold">
            {uploading ? "Uploading files…" : "Drag and drop files here, or click to browse"}
          </p>
          <p className="mt-1 text-xs text-text-muted">
            Duplicate files are detected automatically by SHA-256 hash.
          </p>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={ACCEPT}
            onChange={(e) => handleFiles(e.target.files)}
            className="hidden"
          />
        </div>

        {error && (
          <div className="card border-danger/40 bg-danger/10 p-4 text-sm text-danger">{error}</div>
        )}

        {results.length > 0 && (
          <div className="card p-4">
            <h2 className="mb-3 text-base font-bold">Last Upload Batch</h2>
            <ul className="divide-y divide-border text-sm">
              {results.map((r, i) => (
                <li key={i} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div className="flex items-center gap-2">
                    {r.status === "queued" && <CheckCircle2 size={16} className="text-primary" />}
                    {r.status === "duplicate" && <CopyCheck size={16} className="text-text-muted" />}
                    {r.status === "rejected" && <AlertCircle size={16} className="text-danger" />}
                    <span className="font-semibold">{r.file_name}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    {r.error && <span className="text-xs text-danger">{r.error.message}</span>}
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${badge(r.status)}`}>
                      {r.status}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="card p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-bold">Ingestion Queue</h2>
            <button
              onClick={loadTasks}
              className="flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
            >
              <RotateCcw size={13} />
              Refresh
            </button>
          </div>
          {tasks.length === 0 ? (
            <p className="text-sm text-text-muted">No ingestion tasks recorded yet.</p>
          ) : (
            <ul className="divide-y divide-border text-sm">
              {tasks.map((t) => (
                <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div>
                    <div className="font-semibold">{t.name}</div>
                    <div className="text-xs text-text-muted">{t.detail ?? t.status}</div>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 font-mono text-xs font-semibold ${
                      t.status === "done"
                        ? "bg-success/15 text-success"
                        : t.status === "failed"
                        ? "bg-danger/15 text-danger"
                        : t.status === "running"
                        ? "bg-primary-soft text-primary"
                        : "bg-surface-2 text-text-muted"
                    }`}
                  >
                    {t.status}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

export { retryFile };
