import { create } from "zustand";
export type Theme = "light" | "dark" | "system";
const read = (): Theme => { try { return (localStorage.getItem("omrag.theme") as Theme) || "system"; } catch { return "system"; } };
export function applyTheme(t: Theme) {
  const dark = t === "dark" || (t === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}
export const useUI = create<{ theme: Theme; setTheme: (t: Theme) => void; page: string; go: (p: string) => void }>((set) => ({
  theme: read(), page: "chat", go: (page) => set({ page }),
  setTheme: (theme) => { try { localStorage.setItem("omrag.theme", theme); } catch { /* ignore */ } applyTheme(theme); set({ theme }); },
}));
