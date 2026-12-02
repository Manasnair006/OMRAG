import { create } from "zustand";
import type { UserInfo } from "../api/types";

const TOKEN_KEY = "omrag.token";

const readToken = (): string | null => {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
};

const writeToken = (token: string | null) => {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
};

interface AuthState {
  token: string | null;
  user: UserInfo | null;
  checking: boolean;
  sessionMessage: string | null;
  setToken: (token: string | null) => void;
  setSession: (token: string | null, user: UserInfo | null) => void;
  setChecking: (checking: boolean) => void;
  expireSession: (message?: string) => void;
  clearSessionMessage: () => void;
}

export const useAuth = create<AuthState>((set) => ({
  token: readToken(),
  user: null,
  checking: true,
  sessionMessage: null,
  setToken: (token) => {
    writeToken(token);
    set({ token });
  },
  setSession: (token, user) => {
    if (token !== undefined) writeToken(token);
    set({ token, user, checking: false, sessionMessage: null });
  },
  setChecking: (checking) => set({ checking }),
  expireSession: (message) => {
    writeToken(null);
    set({
      token: null,
      user: null,
      checking: false,
      sessionMessage: message ?? "Session expired. Please sign in again.",
    });
  },
  clearSessionMessage: () => set({ sessionMessage: null }),
}));
