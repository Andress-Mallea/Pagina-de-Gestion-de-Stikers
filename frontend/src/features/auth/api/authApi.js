import { djangoApi, DJANGO_API_URL } from '../../../shared/api/endpoints';
import { refreshAccessToken } from '../../../shared/api/client';

// Evita doble canje de exchange_code de un solo uso bajo <StrictMode> en desarrollo
const inflightOAuthExchanges = new Map();

export function normalizeUser(raw) {
  if (!raw) return null;
  const user = raw.usuario ?? raw.user ?? raw;
  if (!user || !user.id) return null;

  const rol =
    typeof user.rol === 'string'
      ? user.rol
      : user.rol?.codigo || user.rol?.nombre || user.role || '';

  return {
    id: user.id,
    email: user.email || '',
    nombre: user.nombre || user.nombre_completo || user.email || 'Usuario',
    rol: String(rol).toUpperCase(),
    permisos: Array.isArray(user.permisos) ? user.permisos : [],
  };
}

export async function loginWithPassword({ email, password }) {
  const data = await djangoApi.post(
    '/api/auth/login',
    { email: email.trim().toLowerCase(), password },
    { skipAuth: true },
  );
  return {
    accessToken: data.access_token,
    user: normalizeUser(data),
  };
}

export async function registerClient({ nombre, email, password }) {
  // Nota: si el serializer de Django espera `nombre_completo` en vez de `nombre`,
  // ajusta aquí en un solo lugar gracias al patrón Adapter.
  const data = await djangoApi.post(
    '/api/auth/register',
    {
      nombre: nombre.trim(),
      email: email.trim().toLowerCase(),
      password,
    },
    { skipAuth: true },
  );
  return {
    accessToken: data.access_token,
    user: normalizeUser(data),
  };
}

export function getOAuthLoginUrl(provider) {
  return `${DJANGO_API_URL}/api/auth/oauth/${provider}/login`;
}

export function exchangeOAuthCode(code) {
  if (inflightOAuthExchanges.has(code)) {
    return inflightOAuthExchanges.get(code);
  }

  const promise = djangoApi
    .post('/api/auth/oauth/exchange', { code }, { skipAuth: true })
    .then((data) => ({
      accessToken: data.access_token,
      user: normalizeUser(data),
    }))
    .finally(() => {
      // Mantiene deduplicación breve frente al doble montaje inmediato de StrictMode
      setTimeout(() => inflightOAuthExchanges.delete(code), 5000);
    });

  inflightOAuthExchanges.set(code, promise);
  return promise;
}

export async function fetchCurrentUser(signal) {
  const data = await djangoApi.get('/api/auth/me', { signal });
  return normalizeUser(data);
}

export async function restoreSessionFromCookie() {
  const refreshed = await refreshAccessToken();
  const maybeUser = normalizeUser(refreshed);
  if (maybeUser) {
    return { accessToken: refreshed.access_token, user: maybeUser };
  }
  const user = await fetchCurrentUser();
  return { accessToken: refreshed.access_token, user };
}

export async function logoutBackend() {
  return djangoApi.post('/api/auth/logout', undefined, { _retried: true });
}