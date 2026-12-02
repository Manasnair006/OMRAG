import { useEffect, useState, type FormEvent } from "react";
import { Download, RefreshCw, Search } from "lucide-react";
import { ApiError, downloadLogsCsv, getLogs } from "../api/client";
import type { AuditLogRow } from "../api/types";

export function LogsPage() {
  const [rows, setRows] = useState<AuditLogRow[]>([]);
  const [action, setAction] = useState("");
  const [username, setUsername] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setRows(
        await getLogs({
          action: action.trim() || undefined,
          username: username.trim() || undefined,
          limit: 250,
        })
      );
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to load audit logs.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const onFilter = (e: FormEvent) => {
    e.preventDefault();
    load();
  };

  async function onExportCsv() {
    setError(null);
    try {
      await downloadLogsCsv({
        action: action.trim() || undefined,
        username: username.trim() || undefined,
        limit: 500,
      });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "CSV download failed.");
    }
  }

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mx-auto max-w-6xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold">Audit Logs</h1>
            <p className="text-sm text-text-muted">
              Append-only audit trail of logins, uploads, queries, evaluations, and admin actions.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={onExportCsv}
              className="flex items-center gap-1.5 rounded-ctl border border-border bg-surface px-3 py-2 text-sm font-semibold hover:bg-surface-2"
            >
              <Download size={15} />
              Export CSV
            </button>
            <button
              onClick={load}
              aria-label="Refresh logs"
              className="rounded-ctl border border-border bg-surface p-2 text-text-muted hover:bg-surface-2"
            >
              <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
            </button>
          </div>
        </div>

        {error && (
          <div className="card border-danger/40 bg-danger/10 p-3 text-sm text-danger">{error}</div>
        )}

        <form onSubmit={onFilter} className="card flex flex-wrap items-center gap-3 p-3">
          <input
            value={action}
            onChange={(e) => setAction(e.target.value)}
            placeholder="Filter by action (e.g. login, query, upload)…"
            className="min-w-[200px] flex-1 rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm"
          />
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="Filter by username…"
            className="min-w-[160px] rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm"
          />
          <button
            type="submit"
            className="flex items-center gap-1 rounded-ctl bg-primary px-3 py-1.5 text-sm font-semibold text-on-primary"
          >
            <Search size={14} />
            Filter
          </button>
        </form>

        <div className="card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-surface-2 uppercase text-text-muted">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Target</th>
                <th className="px-4 py-3">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border font-mono">
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center font-sans text-sm text-text-muted">
                    {loading ? "Loading audit logs…" : "No audit entries match your filter."}
                  </td>
                </tr>
              ) : (
                rows.map((r) => (
                  <tr key={r.log_id} className="hover:bg-surface-2/50">
                    <td className="whitespace-nowrap px-4 py-2.5 text-text-muted">{r.timestamp}</td>
                    <td className="px-4 py-2.5 font-sans font-semibold">{r.username ?? "—"}</td>
                    <td className="px-4 py-2.5 text-primary">{r.action}</td>
                    <td className="max-w-[180px] truncate px-4 py-2.5 text-text-muted">
                      {r.target || "—"}
                    </td>
                    <td className="max-w-md truncate px-4 py-2.5 font-sans">{r.detail || "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
