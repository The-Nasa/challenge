import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  api,
  clearStoredSession,
  getStoredToken,
  getStoredUser,
  setStoredSession,
} from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => getStoredUser());
  const [loading, setLoading] = useState(() => Boolean(getStoredToken()));
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState('');

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return null;
    }
    try {
      const me = await api.get('/api/v1/auth/me');
      setUser(me);
      setStoredSession(token, me);
      return me;
    } catch {
      clearStoredSession();
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (getStoredToken()) {
      refreshUser();
    } else {
      setLoading(false);
    }
  }, [refreshUser]);

  useEffect(() => {
    const handleExpired = (ev) => {
      clearStoredSession();
      setUser(null);
      setSessionExpiredMessage(
        ev?.detail?.message ||
          'Tu sesión expiró por inactividad (30 min). Inicia sesión nuevamente.'
      );
    };
    window.addEventListener('auth:expired', handleExpired);
    return () => window.removeEventListener('auth:expired', handleExpired);
  }, []);

  // Re-validate session when tab regains focus after inactivity
  useEffect(() => {
    let lastInteraction = Date.now();
    const markActivity = () => {
      lastInteraction = Date.now();
    };
    const handleVisibility = () => {
      if (document.visibilityState === 'visible' && getStoredToken()) {
        const idleMs = Date.now() - lastInteraction;
        if (idleMs > 5 * 60 * 1000) {
          refreshUser();
        }
      }
    };
    window.addEventListener('click', markActivity);
    window.addEventListener('keydown', markActivity);
    document.addEventListener('visibilitychange', handleVisibility);
    return () => {
      window.removeEventListener('click', markActivity);
      window.removeEventListener('keydown', markActivity);
      document.removeEventListener('visibilitychange', handleVisibility);
    };
  }, [refreshUser]);

  const login = useCallback(async (email, password) => {
    setSessionExpiredMessage('');
    const data = await api.post('/api/v1/auth/login', {
      email: email.trim().toLowerCase(),
      password,
    });
    setStoredSession(data.access_token, data.user);
    setUser(data.user);
    return data;
  }, []);

  const logout = useCallback(async () => {
    try {
      if (getStoredToken()) {
        await api.post('/api/v1/auth/logout', {}, { skipAuthRedirect: true });
      }
    } catch {
      // Ignore network/already-expired errors on logout
    } finally {
      clearStoredSession();
      setUser(null);
      setSessionExpiredMessage('');
    }
  }, []);

  const clearExpiredMessage = useCallback(() => setSessionExpiredMessage(''), []);

  const value = {
    user,
    loading,
    isAuthenticated: Boolean(user),
    isAdmin: user?.role === 'admin',
    isOperador: user?.role === 'operador',
    sessionExpiredMessage,
    clearExpiredMessage,
    login,
    logout,
    refreshUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth debe usarse dentro de AuthProvider');
  return ctx;
}
