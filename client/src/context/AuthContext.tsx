import React, { createContext, useContext, useEffect, useState } from 'react';
import { authApi } from '../services/api';
import type { User } from '../types/echo';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  authNotice?: string | null;
  clearAuthNotice?: () => void;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName?: string) => Promise<void>;
  demoLogin?: () => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [authNotice, setAuthNotice] = useState<string | null>(null);

  useEffect(() => {
    const handleUnauthorized = (ev: Event) => {
      const detail = (ev as CustomEvent<string>).detail;
      sessionStorage.removeItem('echo_token');
      setUser(null);
      setAuthNotice(
        detail || 'Your session expired or the backend instance restarted. Please sign in again.'
      );
    };
    window.addEventListener('echo:unauthorized', handleUnauthorized);

    const token = sessionStorage.getItem('echo_token');
    if (!token) {
      setLoading(false);
      return () => window.removeEventListener('echo:unauthorized', handleUnauthorized);
    }
    authApi
      .me()
      .then((u) => setUser(u))
      .catch(() => {
        sessionStorage.removeItem('echo_token');
        setUser(null);
      })
      .finally(() => setLoading(false));

    return () => window.removeEventListener('echo:unauthorized', handleUnauthorized);
  }, []);

  const login = async (email: string, password: string) => {
    const res = await authApi.login({ email, password });
    sessionStorage.setItem('echo_token', res.access_token);
    setAuthNotice(null);
    setUser(res.user);
  };

  const register = async (email: string, password: string, fullName?: string) => {
    const res = await authApi.register({ email, password, full_name: fullName });
    sessionStorage.setItem('echo_token', res.access_token);
    setAuthNotice(null);
    setUser(res.user);
  };

  const demoLogin = async () => {
    const res = await authApi.demoSession();
    sessionStorage.setItem('echo_token', res.access_token);
    setAuthNotice(null);
    setUser(res.user);
  };

  const logout = () => {
    sessionStorage.removeItem('echo_token');
    setAuthNotice(null);
    setUser(null);
  };

  const clearAuthNotice = () => setAuthNotice(null);

  return (
    <AuthContext.Provider
      value={{ user, loading, authNotice, clearAuthNotice, login, register, demoLogin, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
