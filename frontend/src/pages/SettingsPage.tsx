import { useEffect, useState, type FormEvent } from "react";
import { Save, UserPlus, Trash2 } from "lucide-react";
import {
  ApiError,
  createUser,
  deleteUser,
  getSettings,
  listUsers,
  patchUser,
  updateSettings,
} from "../api/client";
import type { AdminUserRow, AppSettings, Role } from "../api/types";
import { useAuth } from "../store/authStore";

const BOOL_KEYS = new Set(["USE_RERANKER", "LAN_ACCESS"]);
const NUM_KEYS = new Set([
  "MAX_UPLOAD_MB",
  "CHUNK_TOKENS",
  "CHUNK_OVERLAP_PCT",
  "DEFAULT_K",
  "RELEVANCE_THRESHOLD",
  "LLM_CTX",
  "IDLE_UNLOAD_SECONDS",
  "SESSION_MINUTES",
]);

export function SettingsPage() {
  const me = useAuth((s) => s.user);
  const [tab, setTab] = useState<"system" | "users">("system");
  const [settings, setSettings] = useState<AppSettings>({});
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [newUsername, setNewUsername] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState<Role>("analyst");
  const [newEvaluator, setNewEvaluator] = useState(false);

  const loadSettings = async () => {
    try {
      setSettings(await getSettings());
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to load settings.");
    }
  };

  const loadUsers = async () => {
    try {
      setUsers(await listUsers());
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to load users.");
    }
  };

  useEffect(() => {
    loadSettings();
    loadUsers();
  }, []);

  async function onSaveSettings(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const payload: Record<string, string | number | boolean> = {};
      for (const [k, v] of Object.entries(settings)) {
        if (k === "note") continue;
        if (BOOL_KEYS.has(k)) payload[k] = Boolean(v);
        else if (NUM_KEYS.has(k)) payload[k] = Number(v);
        else payload[k] = String(v);
      }
      const res = await updateSettings(payload);
      setSettings(res);
      setNotice(res.note ? `Saved. ${res.note}` : "Settings saved.");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  }

  async function onCreateUser(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await createUser({
        username: newUsername.trim(),
        password: newPassword,
        role: newRole,
        is_evaluator: newEvaluator,
      });
      setNewUsername("");
      setNewPassword("");
      setNewEvaluator(false);
      setNotice("User created.");
      await loadUsers();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to create user.");
    }
  }

  async function onToggleUser(uid: string, patch: { role?: Role; is_evaluator?: boolean; active?: boolean }) {
    setError(null);
    try {
      await patchUser(uid, patch);
      await loadUsers();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to update user.");
    }
  }

  async function onDeleteUser(u: AdminUserRow) {
    if (!confirm(`Delete user "${u.username}"?`)) return;
    setError(null);
    try {
      await deleteUser(u.user_id);
      await loadUsers();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to delete user.");
    }
  }

  const keys = Object.keys(settings).filter((k) => k !== "note").sort();

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mx-auto max-w-5xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold">Settings & Users</h1>
            <p className="text-sm text-text-muted">
              Configure runtime retrieval, LLM endpoints, and analyst/admin accounts.
            </p>
          </div>
          <div className="flex gap-1 rounded-ctl border border-border bg-surface p-1">
            {(["system", "users"] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`rounded-ctl px-3 py-1.5 text-sm font-semibold capitalize ${
                  tab === t ? "bg-primary text-on-primary" : "text-text-muted"
                }`}
              >
                {t}
              </button>
            ))}
          </div>
        </div>

        {notice && (
          <div className="card border-success/40 bg-success/10 p-3 text-sm text-success">{notice}</div>
        )}
        {error && (
          <div className="card border-danger/40 bg-danger/10 p-3 text-sm text-danger">{error}</div>
        )}

        {tab === "system" ? (
          <form onSubmit={onSaveSettings} className="card space-y-4 p-5">
            <div className="grid gap-4 sm:grid-cols-2">
              {keys.map((k) => {
                const v = settings[k];
                if (BOOL_KEYS.has(k)) {
                  return (
                    <label
                      key={k}
                      className="flex items-center justify-between rounded-ctl border border-border bg-bg px-3 py-2.5 text-sm"
                    >
                      <span className="font-mono text-xs font-semibold">{k}</span>
                      <input
                        type="checkbox"
                        checked={Boolean(v)}
                        onChange={(e) => setSettings({ ...settings, [k]: e.target.checked })}
                      />
                    </label>
                  );
                }
                if (k === "LLM_BACKEND") {
                  return (
                    <label key={k} className="block text-sm">
                      <span className="font-mono text-xs font-semibold text-text-muted">{k}</span>
                      <select
                        value={String(v ?? "llama_server")}
                        onChange={(e) => setSettings({ ...settings, [k]: e.target.value })}
                        className="mt-1 w-full rounded-ctl border border-border bg-bg px-3 py-2 text-sm font-mono"
                      >
                        <option value="llama_server">llama_server</option>
                        <option value="ollama">ollama</option>
                      </select>
                    </label>
                  );
                }
                return (
                  <label key={k} className="block text-sm">
                    <span className="font-mono text-xs font-semibold text-text-muted">{k}</span>
                    <input
                      type={NUM_KEYS.has(k) ? "number" : "text"}
                      step={k === "RELEVANCE_THRESHOLD" ? "0.05" : "1"}
                      value={String(v ?? "")}
                      onChange={(e) => setSettings({ ...settings, [k]: e.target.value })}
                      className="mt-1 w-full rounded-ctl border border-border bg-bg px-3 py-2 text-sm font-mono"
                    />
                  </label>
                );
              })}
            </div>
            <div className="flex justify-end border-t border-border pt-4">
              <button
                type="submit"
                disabled={saving}
                className="flex items-center gap-1.5 rounded-ctl bg-primary px-4 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover disabled:opacity-50"
              >
                <Save size={15} />
                {saving ? "Saving…" : "Save Settings"}
              </button>
            </div>
          </form>
        ) : (
          <div className="space-y-5">
            <form onSubmit={onCreateUser} className="card space-y-3 p-4">
              <h2 className="flex items-center gap-2 text-base font-bold">
                <UserPlus size={16} className="text-primary" />
                Create User
              </h2>
              <div className="grid gap-3 sm:grid-cols-4">
                <input
                  value={newUsername}
                  onChange={(e) => setNewUsername(e.target.value)}
                  placeholder="Username (min 3 chars)"
                  required
                  className="rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm"
                />
                <input
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Password (min 8 chars)"
                  required
                  className="rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm"
                />
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value as Role)}
                  className="rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm"
                >
                  <option value="analyst">analyst</option>
                  <option value="admin">admin</option>
                </select>
                <div className="flex items-center justify-between gap-2">
                  <label className="flex items-center gap-1.5 text-xs">
                    <input
                      type="checkbox"
                      checked={newEvaluator}
                      onChange={(e) => setNewEvaluator(e.target.checked)}
                    />
                    Evaluator
                  </label>
                  <button
                    type="submit"
                    className="rounded-ctl bg-primary px-3 py-1.5 text-xs font-semibold text-on-primary"
                  >
                    Add
                  </button>
                </div>
              </div>
            </form>

            <div className="card overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border bg-surface-2 text-xs uppercase text-text-muted">
                  <tr>
                    <th className="px-4 py-3">Username</th>
                    <th className="px-4 py-3">Role</th>
                    <th className="px-4 py-3">Evaluator</th>
                    <th className="px-4 py-3">Active</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {users.map((u) => {
                    const isSelf = me?.user_id === u.user_id;
                    return (
                      <tr key={u.user_id}>
                        <td className="px-4 py-3 font-semibold">{u.username}</td>
                        <td className="px-4 py-3">
                          <select
                            disabled={isSelf}
                            value={u.role}
                            onChange={(e) =>
                              onToggleUser(u.user_id, { role: e.target.value as Role })
                            }
                            className="rounded-ctl border border-border bg-bg px-2 py-1 text-xs font-mono disabled:opacity-60"
                          >
                            <option value="analyst">analyst</option>
                            <option value="admin">admin</option>
                          </select>
                        </td>
                        <td className="px-4 py-3">
                          <input
                            type="checkbox"
                            checked={Boolean(u.is_evaluator)}
                            onChange={(e) =>
                              onToggleUser(u.user_id, { is_evaluator: e.target.checked })
                            }
                          />
                        </td>
                        <td className="px-4 py-3">
                          <input
                            type="checkbox"
                            disabled={isSelf}
                            checked={Boolean(u.active)}
                            onChange={(e) =>
                              onToggleUser(u.user_id, { active: e.target.checked })
                            }
                          />
                        </td>
                        <td className="px-4 py-3 text-right">
                          {!isSelf && (
                            <button
                              onClick={() => onDeleteUser(u)}
                              title="Delete user"
                              className="rounded-ctl border border-border p-1.5 text-danger hover:bg-danger/10"
                            >
                              <Trash2 size={14} />
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
