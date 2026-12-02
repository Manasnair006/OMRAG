import { create } from "zustand";
import type { QueryResponse } from "../api/types";

export interface Msg {
  id: string;
  role: "user" | "assistant";
  text: string;
  res?: QueryResponse;
  streaming?: boolean;
  error?: string;
}

export interface Chat {
  id: string;
  sessionId?: string;
  title: string;
  msgs: Msg[];
  ts: number;
}

const KEY = "omrag.chats";
const load = (): Chat[] => {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "[]");
  } catch {
    return [];
  }
};
const save = (c: Chat[]) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(c.slice(0, 50)));
  } catch {
    /* storage unavailable */
  }
};

interface S {
  chats: Chat[];
  activeId: string | null;
  newChat: () => string;
  setActive: (id: string) => void;
  remove: (id: string) => void;
  update: (id: string, fn: (c: Chat) => Chat) => void;
}

export const useChats = create<S>((set, get) => ({
  chats: load(),
  activeId: null,
  newChat: () => {
    const c: Chat = { id: crypto.randomUUID(), title: "New chat", msgs: [], ts: Date.now() };
    const chats = [c, ...get().chats];
    save(chats);
    set({ chats, activeId: c.id });
    return c.id;
  },
  setActive: (activeId) => set({ activeId }),
  remove: (id) => {
    const chats = get().chats.filter((c) => c.id !== id);
    save(chats);
    set({ chats, activeId: get().activeId === id ? null : get().activeId });
  },
  update: (id, fn) => {
    const chats = get().chats.map((c) => (c.id === id ? fn(c) : c));
    save(chats);
    set({ chats });
  },
}));
