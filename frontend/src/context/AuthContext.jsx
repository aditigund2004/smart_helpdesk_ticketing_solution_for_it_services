import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiGet, apiPost } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [sessionState, setSessionState] = useState({
    authenticated: false,
    user: null,
    orgFeatures: {},
    userPerms: {},
    navNotifications: [],
    navUnreadCount: 0,
    impersonation: null,
    impersonationCsrfToken: null,
    announcements: [],
    unreadAnnouncementCount: 0,
    platformName: 'SmartDesk AI',
    maintenanceMode: false,
  });
  const [loading, setLoading] = useState(true);
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem('smartdesk_theme') || 'light';
    } catch {
      return 'light';
    }
  });
  const [toasts, setToasts] = useState([]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('smartdesk_theme', theme);
    } catch {
      // ignore storage failure
    }
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback((message, type = 'info') => {
    const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const applySessionPayload = useCallback((data) => {
    setSessionState({
      authenticated: Boolean(data.authenticated),
      user: data.user || null,
      orgFeatures: data.org_features || {},
      userPerms: data.user_perms || {},
      navNotifications: data.nav_notifications || [],
      navUnreadCount: data.nav_unread_count || 0,
      impersonation: data.impersonation || null,
      impersonationCsrfToken: data.impersonation_csrf_token || null,
      announcements: data.announcements || [],
      unreadAnnouncementCount: data.unread_announcement_count || 0,
      platformName: data.platform_name || 'SmartDesk AI',
      maintenanceMode: Boolean(data.maintenance_mode),
    });
  }, []);

  const refreshAuth = useCallback(async () => {
    try {
      const data = await apiGet('/api/auth/me');
      applySessionPayload(data);
      return data;
    } catch {
      setSessionState((prev) => ({ ...prev, authenticated: false, user: null }));
      return null;
    } finally {
      setLoading(false);
    }
  }, [applySessionPayload]);

  useEffect(() => {
    refreshAuth();
  }, [refreshAuth]);

  const logout = useCallback(async () => {
    try {
      await apiPost('/api/auth/logout', {});
    } catch {
      // clear locally anyway
    }
    setSessionState((prev) => ({
      ...prev,
      authenticated: false,
      user: null,
      impersonation: null,
      impersonationCsrfToken: null,
      navNotifications: [],
      navUnreadCount: 0,
    }));
  }, []);

  const exitImpersonation = useCallback(async () => {
    const data = await apiPost('/api/saas/impersonation/exit', {
      csrf_token: sessionState.impersonationCsrfToken || '',
    });
    applySessionPayload(data);
    addToast(data.message || 'Returned to your Super Admin session.', 'success');
    return data;
  }, [sessionState.impersonationCsrfToken, applySessionPayload, addToast]);

  const markAnnouncementRead = useCallback(async (annId) => {
    try {
      const res = await apiPost(`/api/announcements/${annId}/read`, {});
      setSessionState((prev) => ({
        ...prev,
        announcements: res.announcements || prev.announcements.map((a) => (a.id === annId ? { ...a, is_read: true } : a)),
        unreadAnnouncementCount: res.unread_count ?? prev.unreadAnnouncementCount,
      }));
    } catch {
      // ignore non-critical mark read error
    }
  }, []);

  const hasPerm = useCallback(
    (moduleKey, action = 'view') => {
      const role = sessionState.user?.role;
      if (role === 'super_admin') return true;
      const perms = sessionState.userPerms;
      if (!perms || Object.keys(perms).length === 0) return true;
      const mod = perms[moduleKey];
      if (!mod) return true;
      return Boolean(mod[action]);
    },
    [sessionState.user?.role, sessionState.userPerms]
  );

  const hasFeature = useCallback(
    (featureKey) => {
      const role = sessionState.user?.role;
      if (role === 'super_admin') return true;
      const feats = sessionState.orgFeatures;
      if (!feats || Object.keys(feats).length === 0) return true;
      if (!(featureKey in feats)) return true;
      return Boolean(feats[featureKey]);
    },
    [sessionState.user?.role, sessionState.orgFeatures]
  );

  const value = {
    ...sessionState,
    loading,
    theme,
    toggleTheme,
    toasts,
    addToast,
    removeToast,
    refreshAuth,
    applySessionPayload,
    logout,
    exitImpersonation,
    markAnnouncementRead,
    hasPerm,
    hasFeature,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
