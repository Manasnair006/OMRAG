import { useState, type FormEvent } from "react";
import { Lock, ShieldCheck, AlertCircle } from "lucide-react";
import { ApiError, getMe, login } from "../api/client";
import { useAuth } from "../store/authStore";
import { Logo, Rings } from "./ui";

export function LoginScreen() {
  const { sessionMessage, clearSessionMessage, setToken, setSession } = useAuth();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!username.trim() || !password) return;
    setBusy(true);
    setError(null);
    clearSessionMessage();
    try {
      const res = await login(username.trim(), password);
      setToken(res.token);
      const me = await getMe(true);
      setSession(res.token, me);
    } catch (err) {
      setToken(null);
      setError(err instanceof ApiError ? err.message : "Could not sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="relative flex min-h-full items-center justify-center overflow-hidden bg-bg p-6">
      <Rings />
      <div className="card relative w-full max-w-md p-8">
        <div className="mb-6 flex items-center justify-between">
          <Logo />
          <span className="flex items-center gap-1 rounded-full border border-success px-2.5 py-0.5 text-xs font-bold text-success">
            <ShieldCheck size={13} aria-hidden />
            OFFLINE
          </span>
        </div>

        <h1 className="text-xl font-extrabold">Sign in to OMRAG</h1>
        <p className="mt-1 text-sm text-text-muted">
          Offline multimodal search & verifiable RAG workspace.
        </p>

        {(sessionMessage || error) && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-ctl border border-danger/40 bg-danger/10 px-3 py-2.5 text-sm text-danger"
          >
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <span>{error ?? sessionMessage}</span>
          </div>
        )}

        <form onSubmit={onSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="login-user" className="block text-sm font-semibold">
              Username
            </label>
            <input
              id="login-user"
              type="text"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="mt-1 w-full rounded-ctl border border-border bg-bg px-3 py-2 text-sm"
              required
            />
          </div>
          <div>
            <label htmlFor="login-pass" className="block text-sm font-semibold">
              Password
            </label>
            <input
              id="login-pass"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-ctl border border-border bg-bg px-3 py-2 text-sm"
              placeholder="Enter your password"
              required
            />
          </div>
          <button
            type="submit"
            disabled={busy || !username.trim() || !password}
            className="flex w-full items-center justify-center gap-2 rounded-ctl bg-primary py-2.5 text-sm font-semibold text-on-primary hover:bg-primary-hover disabled:opacity-50"
          >
            <Lock size={15} />
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </div>
    </div>
  );
}
