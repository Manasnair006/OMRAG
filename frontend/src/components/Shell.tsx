import { LayoutDashboard, MessageSquare, Upload, Library, FileSearch, FlaskConical, Settings, ScrollText, ShieldCheck, Plus, Trash2, Sun, Moon, Monitor } from "lucide-react";
import { useEffect, useState } from "react";
import { useUI, type Theme } from "../store/uiStore";
import { useChats } from "../store/chatStore";
import { getTasks } from "../api/client";
import type { Task } from "../api/types";
import { Logo } from "./ui";
const NAV = [["dashboard", "Dashboard", LayoutDashboard], ["chat", "Chat", MessageSquare], ["upload", "Upload", Upload], ["library", "Library", Library], ["sources", "Sources", FileSearch], ["evaluation", "Evaluation", FlaskConical], ["settings", "Settings", Settings], ["logs", "Logs", ScrollText]] as const;
export function Sidebar() {
  const { page, go, theme, setTheme } = useUI();
  return <aside className="flex w-56 shrink-0 flex-col border-r border-border bg-surface max-md:w-16" aria-label="Main">
    <div className="p-4"><Logo /></div>
    <nav className="flex-1 space-y-1 px-2">{NAV.map(([id, label, Icon]) => <button key={id} onClick={() => go(id)} aria-label={label} aria-current={page === id ? "page" : undefined}
      className={`flex w-full items-center gap-3 rounded-ctl px-3 py-2 text-sm font-semibold ${page === id ? "bg-primary-soft text-primary" : "text-text-muted hover:bg-surface-2"}`}><Icon size={18} /><span className="max-md:hidden">{label}</span></button>)}</nav>
    <div className="m-3 rounded-ctl bg-surface-2 p-3 text-xs max-md:hidden"><div className="font-semibold">System</div><div className="font-mono text-text-muted">RAM — · models —</div>
      <div className="mt-2 flex gap-1" role="group" aria-label="Theme">{([["light", Sun], ["dark", Moon], ["system", Monitor]] as [Theme, typeof Sun][]).map(([t, I]) => <button key={t} aria-label={t} aria-pressed={theme === t} onClick={() => setTheme(t)} className={`rounded p-1.5 ${theme === t ? "bg-primary text-on-primary" : ""}`}><I size={14} /></button>)}</div></div>
  </aside>;
}
export const TopBar = () => <header className="flex h-12 items-center justify-end border-b border-border bg-surface px-4">
  <span className="flex items-center gap-1.5 rounded-full border border-success px-3 py-1 text-xs font-bold text-success"><span className="h-2 w-2 rounded-full bg-success" /><ShieldCheck size={14} aria-hidden />OFFLINE</span></header>;
const dot = { done: "bg-success", running: "bg-primary animate-pulse", failed: "bg-danger", queued: "bg-text-muted" };
export function ChatList() {
  const { chats, activeId, newChat, setActive, remove } = useChats(); const [tab, setTab] = useState<"chats" | "tasks">("chats"); const [q, setQ] = useState("");
  const [tasks, setTasks] = useState<Task[]>([]);
  useEffect(() => { if (tab !== "tasks") return; let on = true; const poll = async () => { const r = await getTasks(); if (!on) return; setTasks(r.tasks); if (r.tasks.some(t => t.status === "running")) setTimeout(poll, 2000); }; poll(); return () => { on = false; }; }, [tab]);
  const day = new Date().setHours(0, 0, 0, 0); const list = chats.filter(c => c.title.toLowerCase().includes(q.toLowerCase()));
  const group = (name: string, xs: typeof chats) => xs.length > 0 && <div key={name}><div className="px-2 pt-3 text-xs font-semibold text-text-muted">{name}</div>{xs.map(c => <div key={c.id} className={`group flex items-center rounded-ctl ${c.id === activeId ? "bg-primary-soft" : "hover:bg-surface-2"}`}>
    <button onClick={() => setActive(c.id)} className="flex-1 truncate px-2 py-1.5 text-left text-sm">{c.title}</button>
    <button aria-label={`Delete ${c.title}`} onClick={() => remove(c.id)} className="p-1.5 opacity-0 focus:opacity-100 group-hover:opacity-100"><Trash2 size={14} /></button></div>)}</div>;
  return <div className="flex w-64 shrink-0 flex-col border-r border-border bg-surface p-3 max-lg:hidden">
    <button onClick={newChat} className="flex items-center justify-center gap-1 rounded-ctl bg-primary py-2 text-sm font-semibold text-on-primary"><Plus size={16} />New chat</button>
    <div className="mt-3 flex gap-1" role="tablist">{(["chats", "tasks"] as const).map(t => <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)} className={`flex-1 rounded-ctl py-1 text-sm font-semibold capitalize ${tab === t ? "bg-surface-2" : "text-text-muted"}`}>{t}</button>)}</div>
    {tab === "chats" ? <><input aria-label="Search chats" placeholder="Search" value={q} onChange={e => setQ(e.target.value)} className="mt-2 rounded-ctl border border-border bg-bg px-3 py-1.5 text-sm" />
      <div className="mt-1 flex-1 overflow-y-auto">{list.length ? [group("Today", list.filter(c => c.ts >= day)), group("Earlier", list.filter(c => c.ts < day))] : <p className="p-3 text-sm text-text-muted">No chats yet. Ask your first question.</p>}</div></>
      : <ul className="mt-2 space-y-2 overflow-y-auto">{tasks.map(t => <li key={t.id} className="flex items-start gap-2 text-sm"><span className={`mt-1.5 h-2.5 w-2.5 rounded-full ${dot[t.status]}`} /><div><div className="font-semibold">{t.name}</div><div className="text-xs text-text-muted">{t.detail ?? t.status}</div></div></li>)}</ul>}
  </div>;
}
