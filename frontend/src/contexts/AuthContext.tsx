"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { fetchApi } from "@/lib/api";

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  picture: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (credential: string) => Promise<boolean>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const clientId =
  (import.meta as { env?: { VITE_GOOGLE_CLIENT_ID?: string } }).env?.VITE_GOOGLE_CLIENT_ID ?? "";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const res = await fetchApi("api/auth/me");
      const data = await res.json();
      if (data?.ok && data?.user) {
        setUser(data.user);
      } else {
        setUser(null);
      }
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = useCallback(async (credential: string): Promise<boolean> => {
    try {
      const res = await fetchApi("api/auth/google", {
        method: "POST",
        body: JSON.stringify({ credential }),
      });
      const data = await res.json();
      if (data?.ok && data?.user) {
        setUser(data.user);
        return true;
      }
      return false;
    } catch {
      return false;
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await fetchApi("api/auth/logout", { method: "POST" });
    } finally {
      setUser(null);
    }
  }, []);

  const value: AuthContextValue = { user, loading, login, logout, refresh };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

/** Get Google Client ID for GSI (for use in header / Google button). */
export function getGoogleClientId(): string {
  return clientId;
}
