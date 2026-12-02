import { create } from "zustand";

export type Theme = "light" | "dark" | "system";
export type PageId =
  | "dashboard"
  | "chat"
  | "upload"
  | "library"
  | "sources"
  | "evaluation"
  | "settings"
  | "logs";

export interface SourceTarget {
  chunkId?: string | null;
  docId?: string | null;
  page?: number | null;
  startTime?: number | null;
  bbox?: number[] | null;
}

const read = (): Theme => {
  try {
    return (localStorage.getItem("omrag.theme") as Theme) || "system";
  } catch {
    return "system";
  }
};

export function applyTheme(t: Theme) {
  const dark =
    t === "dark" || (t === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}

interface UIState {
  theme: Theme;
  setTheme: (t: Theme) => void;
  page: PageId;
  go: (p: PageId) => void;
  sourceTarget: SourceTarget | null;
  openSource: (target: SourceTarget) => void;
  clearSourceTarget: () => void;
}

export const useUI = create<UIState>((set) => ({
  theme: read(),
  page: "chat",
  sourceTarget: null,
  go: (page) => set({ page }),
  openSource: (sourceTarget) => set({ page: "sources", sourceTarget }),
  clearSourceTarget: () => set({ sourceTarget: null }),
  setTheme: (theme) => {
    try {
      localStorage.setItem("omrag.theme", theme);
    } catch {
      /* ignore */
    }
    applyTheme(theme);
    set({ theme });
  },
}));
