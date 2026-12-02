import {
  LayoutDashboard,
  MessageSquare,
  Upload,
  Library,
  FileSearch,
  FlaskConical,
  Settings,
  ScrollText,
  ShieldCheck,
  ShieldAlert,
  Plus,
  Trash2,
  Sun,
  Moon,
  Monitor,
  LogOut,
  Cpu,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useUI, type PageId, type Theme } from "../store/uiStore";
import { useChats } from "../store/chatStore";
import { useAuth } from "../store/authStore";
import { getStatus, getTasks, logout } from "../api/client";
import type { SystemStatus, Task } from "../api/types";
import { Logo } from "./ui";

const NAV: ReadonlyArray<readonly [PageId, string, typeof LayoutDashboard]> = [
  ["dashboard", "Dashboard", LayoutDashboard],
  ["chat", "Chat", MessageSquare],
  ["upload", "Upload", Upload],
  ["library", "Library", Library],
  ["sources", "Sources", FileSearch],
  ["evaluation", "Evaluation", FlaskConical],
  ["settings", "Settings", Settings],
  ["logs", "Logs", ScrollText],
];

export function Sidebar({ status }: { status: SystemStatus | null }) {
  const { page, go, theme, setTheme } = useUI();
  const user = useAuth((s) => s.user);
  const isAdmin = user?.role === "admin";
  const canEval = isAdmin || Boolean(user?.is_evaluator);

  const visibleNav = NAV.filter(([id]) => {
    if (id === "settings" || id === "logs") return isAdmin;
    if (id === "evaluation") return canEval;
    return true;
  });

  return (
    <aside className="flex w-56 shrink-0 flex-col border-r border-border bg-surface max-md:w-16" aria-label="Main">
      <div className="p-4">
        <Logo />
      </div>
      <nav className="flex-1 space-y-1 px-2">
        {visibleNav.map(([id, label, Icon]) => (
          <button
            key={id}
            onClick={() => go(id)}
            aria-label={label}
            aria-current={page === id ? "page" : undefined}
            className={`flex w-full items-center gap-3 rounded-ctl px-3 py-2 text-sm font-semibold ${
              page === id ? "bg-primary-soft text-primary" : "text-text-muted hover:bg-surface-2"
            }`}
          >
            <Icon size={18} />
            <span className="max-md:hidden">{label}</span>
          </button>
        ))}
      </nav>
      <div className="m-3 rounded-ctl bg-surface-2 p-3 text-xs max-md:hidden">
        <div className="flex items-center justify-between font-semibold">
          <span>System</span>
          {status && (
            <span className={status.llm_reachable ? "text-success" : "text-warning"}>
              {status.llm_reachable ? "LLM ok" : "LLM off"}
            </span>
          )}
        </div>
        <div className="mt-1 font-mono text-text-muted">
          {status
            ? `RAM ${status.ram.process_mb} MB · ${status.loaded_models.length} models`
            : "RAM — · models —"}
        </div>
        {status && status.queue_depth > 0 && (
          <div className="mt-0.5 font-mono text-primary">Queue: {status.queue_depth}</div>
        )}
        <div className="mt-2 flex gap-1" role="group" aria-label="Theme">
          {(
            [
              ["light", Sun],
              ["dark", Moon],
              ["system", Monitor],
            ] as [Theme, typeof Sun][]
          ).map(([t, I]) => (
            <button
              key={t}
              aria-label={t}
              aria-pressed={theme === t}
              onClick={() => setTheme(t)}
              className={`rounded p-1.5 ${theme === t ? "bg-primary text-on-primary" : ""}`}
            >
              <I size={14} />
            </button>
          ))}
        </div>
      </div>
    </aside>
  );
}

export function TopBar({ status }: { status: SystemStatus | null }) {
  const user = useAuth((s) => s.user);
  const go = useUI((s) => s.go);
  const offlineOk = status ? status.offline_ok : true;

  return (
    <header className="flex h-12 items-center justify-between border-b border-border bg-surface px-4">
      <div className="flex items-center gap-2 text-xs">
        {status?.missing_models && status.missing_models.length > 0 && (
          <button
            onClick={() => go("dashboard")}
            className="rounded-full bg-warning/15 px-2.5 py-1 font-semibold text-warning hover:opacity-90"
          >
            {status.missing_models.length} model{status.missing_models.length > 1 ? "s" : ""} missing
          </button>
        )}
      </div>
      <div className="flex items-center gap-2.5">
        {status && (
          <span
            className={`flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
              status.llm_reachable
                ? "border-border text-text-muted"
                : "border-warning/60 text-warning"
            }`}
            title={status.llm_reachable ? "Local LLM server reachable" : "Local LLM server not reachable"}
          >
            <Cpu size={12} aria-hidden />
            {status.llm_reachable ? "LLM Ready" : "LLM Offline"}
          </span>
        )}
        <span
          className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${
            offlineOk ? "border-success text-success" : "border-danger text-danger"
          }`}
        >
          <span className={`h-2 w-2 rounded-full ${offlineOk ? "bg-success" : "bg-danger"}`} />
          {offlineOk ? <ShieldCheck size={14} aria-hidden /> : <ShieldAlert size={14} aria-hidden />}
          {offlineOk ? "OFFLINE" : "GUARD ALERT"}
        </span>
        {user && (
          <div className="flex items-center gap-2 border-l border-border pl-2.5 text-xs">
            <span className="font-semibold">{user.username}</span>
            <span className="rounded-full bg-surface-2 px-2 py-0.5 font-mono text-[11px] uppercase text-text-muted">
              {user.role}
            </span>
            <button
              onClick={() => logout()}
              aria-label="Sign out"
              title="Sign out"
              className="rounded-ctl p-1.5 text-text-muted hover:bg-surface-2 hover:text-text"
            >
              <LogOut size={15} />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}

const dot: Record<Task["status"], string> = {
  done: "bg-success",
  running: "bg-primary animate-pulse",
  failed: "bg-danger",
  queued: "bg-text-muted",
};

export function ChatList() {
  const { chats, activeId, newChat, setActive, remove } = useChats();
  const [tab, setTab] = useState<"chats" | "tasks">("chats");
  const [q, setQ] = useState("");
  const [tasks, setTasks] = useState<Task[]>([]);

  useEffect(() => {
    if (tab !== "tasks") return;
    let on = true;
    let timer: number | undefined;
    const poll = async () => {
      try {
        const rows = await getTasks();
        if (!on) return;
        setTasks(rows);
        if (rows.some((t) => t.status === "running" || t.status === "queued")) {
          timer = window.setTimeout(poll, 2000);
        }
      } catch {
        /* ignore transient errors */
      }
    };
    poll();
    return () => {
      on = false;
      if (timer) clearTimeout(timer);
    };
  }, [tab]);

  const day = new Date().setHours(0, 0, 0, 0);
  const list = chats.filter((c) => c.title.toLowerCase().includes(q.toLowerCase()));
  const group = (name: string, xs: typeof chats) =>
    xs.length > 0 && (
      <div key={name}>
        <div className="px-2 pt-3 text-xs font-semibold text-text-muted">{name}</div>
        {xs.map((c) => (
          <div
            key={c.id}
            className={`group flex items-center rounded-ctl ${
              c.id === activeId ? "bg-primary-soft" : "hover:bg-surface-2"
            }`}
          >
            <button
              onClick={() => setActive(c.id)}
              className="flex-1 truncate px-2 py-1.5 text-left text-sm"
            >
              {c.title}
            </button>
            <button
              aria-label={`Delete ${c.title}`}
              onClick={() => remove(c.id)}
              className="p-1.5 opacity-0 focus:opacity-100 group-hover:opacity-100"
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>
    );

  return (
    <div className="flex w-64 shrink-0 flex-col border-r border-border bg-surface p-3 max-lg:hidden">
      <button
        onClick={newChat}
        className="flex items-center justify-center gap-1 rounded-ctl bg-primary py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover"
      >
        <Plus size={16} />
        New chat
      </button>
      <div className="mt-3 flex gap-1" role="tablist">
        {(["chats", "tasks"] as const).map((t) => (
          <button
            key={t}
            role="tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={`flex-1 rounded-ctl py-1 text-sm font-semibold capitalize ${
              tab === t ? "bg-surface-2" : "text-text-muted"
            }`}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === "chats" ? (
        <>
          <input
            aria-label="Search chats"
            placeholder="Search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            className="mt-2 rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm"
          />
          <div className="mt-1 flex-1 overflow-y-auto">
            {list.length ? (
              [
                group(
                  "Today",
                  list.filter((c) => c.ts >= day)
                ),
                group(
                  "Earlier",
                  list.filter((c) => c.ts < day)
                ),
              ]
            ) : (
              <p className="p-3 text-sm text-text-muted">No chats yet. Ask your first question.</p>
            )}
          </div>
        </>
      ) : (
        <ul className="mt-2 space-y-2 overflow-y-auto">
          {tasks.length === 0 ? (
            <li className="p-3 text-xs text-text-muted">No ingestion tasks yet.</li>
          ) : (
            tasks.map((t) => (
              <li key={t.id} className="flex items-start gap-2 text-sm">
                <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${dot[t.status]}`} />
                <div className="min-w-0">
                  <div className="truncate font-semibold">{t.name}</div>
                  <div className="truncate text-xs text-text-muted">{t.detail ?? t.status}</div>
                </div>
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}

export function useSystemStatus() {
  const user = useAuth((s) => s.user);
  const [status, setStatus] = useState<SystemStatus | null>(null);

  useEffect(() => {
    if (!user) {
      setStatus(null);
      return;
    }
    let active = true;
    const refresh = async () => {
      try {
        const s = await getStatus();
        if (active) setStatus(s);
      } catch {
        /* ignore */
      }
    };
    refresh();
    const id = window.setInterval(refresh, 10000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [user]);

  return status;
}
