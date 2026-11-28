"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import {
  UserProfile,
  loginApi,
  registerApi,
  refreshTokenApi,
  logoutApi,
  fetchMeApi,
} from "./api";

interface AuthContextType {
  user: UserProfile | null;
  accessToken: string | null;
  isLoading: boolean;
  login: (email: string, pass: string) => Promise<void>;
  register: (email: string, name: string, pass: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Silently refresh token
  const refresh = useCallback(async () => {
    try {
      const data = await refreshTokenApi();
      setAccessToken(data.access_token);
      setUser(data.user);
    } catch (error) {
      setAccessToken(null);
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Try initial silent refresh on load
  useEffect(() => {
    refresh();
  }, [refresh]);

  // Periodic automatic token refresh (every 14 minutes)
  useEffect(() => {
    if (!accessToken) return;
    const interval = setInterval(() => {
      refresh();
    }, 14 * 60 * 1000);
    return () => clearInterval(interval);
  }, [accessToken, refresh]);

  const login = async (email: string, pass: string) => {
    setIsLoading(true);
    try {
      const data = await loginApi({ email, password: pass });
      setAccessToken(data.access_token);
      setUser(data.user);
    } finally {
      setIsLoading(false);
    }
  };

  const register = async (email: string, name: string, pass: string) => {
    setIsLoading(true);
    try {
      await registerApi({ email, full_name: name, password: pass });
      // Automatically login after registration
      await login(email, pass);
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    try {
      await logoutApi();
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        isLoading,
        login,
        register,
        logout,
        refresh,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
