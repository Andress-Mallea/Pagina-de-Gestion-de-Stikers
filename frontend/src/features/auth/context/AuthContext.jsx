import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  clearAccessToken,
  registerUnauthorizedHandler,
  setAccessToken,
} from '../../../shared/api/tokenStore';
import { useToast } from '../../../shared/ui/ToastContext';
import {
  exchangeOAuthCode,
  loginWithPassword,
  logoutBackend,
  registerClient,
  restoreSessionFromCookie,
} from '../api/authApi';

const AuthContext = createContext(null);

function purgeBrowserCaches(queryClient, clearToasts) {
  clearAccessToken();
  queryClient.cancelQueries();
  queryClient.clear();
  try {
    sessionStorage.clear();
  } catch {
    // Ignorar en navegadores con almacenamiento restringido
  }
  // Limpia cualquier preferencia/clave propia de la app en localStorage si existiera
  try {
    Object.keys(localStorage).forEach((key) => {
      if (key.startsWith('ferias_')) {
        localStorage.removeItem(key);
      }
    });
  } catch {
    // Ignorar
  }
  clearToasts?.();
}

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const { clearAll: clearToasts, notify } = useToast();
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState('loading'); // 'loading' | 'authenticated' | 'unauthenticated'

  const applyAuthenticatedSession = useCallback(
    ({ accessToken, user: nextUser }) => {
      // Garantiza cero residuos si se cambia de usuario/rol sin pasar por reload
      queryClient.cancelQueries();
      queryClient.clear();
      setAccessToken(accessToken);
      setUser(nextUser);
      setStatus('authenticated');
    },
    [queryClient],
  );

  const handleForcedSignOut = useCallback(() => {
    purgeBrowserCaches(queryClient, clearToasts);
    setUser(null);
    setStatus('unauthenticated');
  }, [queryClient, clearToasts]);

  // Suscribe el cliente HTTP para que un 401 no recuperable purgue sesión al instante
  useEffect(() => {
    return registerUnauthorizedHandler(() => {
      handleForcedSignOut();
      notify('Tu sesión expiró. Vuelve a iniciar sesión.', 'info');
    });
  }, [handleForcedSignOut, notify]);

  // Al iniciar o recargar la página (F5), intenta restaurar sesión vía cookie HttpOnly
  useEffect(() => {
    let active = true;

    async function bootstrap() {
      // Si estamos en el callback de OAuth, dejamos que OAuthCallbackPage canjee el code
      if (window.location.pathname === '/auth/callback') {
        if (active) setStatus('unauthenticated');
        return;
      }

      try {
        const session = await restoreSessionFromCookie();
        if (!active) return;
        applyAuthenticatedSession(session);
      } catch {
        if (!active) return;
        clearAccessToken();
        setUser(null);
        setStatus('unauthenticated');
      }
    }

    bootstrap();
    return () => {
      active = false;
    };
  }, [applyAuthenticatedSession]);

  const login = useCallback(
    async (credentials) => {
      const session = await loginWithPassword(credentials);
      applyAuthenticatedSession(session);
      return session.user;
    },
    [applyAuthenticatedSession],
  );

  const register = useCallback(
    async (payload) => {
      const session = await registerClient(payload);
      applyAuthenticatedSession(session);
      return session.user;
    },
    [applyAuthenticatedSession],
  );

  const completeOAuthLogin = useCallback(
    async (code) => {
      const session = await exchangeOAuthCode(code);
      applyAuthenticatedSession(session);
      return session.user;
    },
    [applyAuthenticatedSession],
  );

  const logout = useCallback(async () => {
    try {
      await logoutBackend();
    } catch {
      // Aun si falla la red, purgamos herméticamente el estado local
    } finally {
      purgeBrowserCaches(queryClient, clearToasts);
      setUser(null);
      setStatus('unauthenticated');
    }
  }, [queryClient, clearToasts]);

  const value = useMemo(
    () => ({
      user,
      status,
      isLoading: status === 'loading',
      isAuthenticated: status === 'authenticated' && Boolean(user),
      login,
      register,
      completeOAuthLogin,
      logout,
    }),
    [user, status, login, register, completeOAuthLogin, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth debe usarse dentro de <AuthProvider>.');
  }
  return ctx;
}