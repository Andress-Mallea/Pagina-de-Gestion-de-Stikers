import { ApiError } from './errors';
import {
  getAccessToken,
  notifySessionExpired,
  setAccessToken,
} from './tokenStore';

const DJANGO_BASE_URL = (import.meta.env.VITE_DJANGO_API_URL || '').replace(/\/$/, '');

// Lock single-flight: si 5 peticiones reciben 401 al mismo tiempo cuando expira el JWT (15m),
// solo se dispara UN POST /api/auth/refresh y todas esperan esa misma promesa.
let inflightRefreshPromise = null;

export async function refreshAccessToken() {
  if (inflightRefreshPromise) {
    return inflightRefreshPromise;
  }

  inflightRefreshPromise = (async () => {
    let response;
    try {
      response = await fetch(`${DJANGO_BASE_URL}/api/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
        headers: { Accept: 'application/json' },
      });
    } catch {
      throw ApiError.networkError();
    }

    const payload = await response.json().catch(() => null);
    if (!response.ok || !payload?.access_token) {
      throw ApiError.fromResponse(response.status, payload, response.statusText);
    }

    setAccessToken(payload.access_token);
    return payload;
  })();

  try {
    return await inflightRefreshPromise;
  } finally {
    inflightRefreshPromise = null;
  }
}

export function buildQueryString(params = {}) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return;
    search.set(key, String(value));
  });
  const qs = search.toString();
  return qs ? `?${qs}` : '';
}

export function createApiClient(baseUrl = '') {
  const normalizedBase = baseUrl.replace(/\/$/, '');

  async function executeFetch(path, options, token) {
    const {
      method = 'GET',
      body,
      params,
      headers = {},
      signal,
      credentials = 'include',
    } = options;

    const url = `${normalizedBase}${path}${buildQueryString(params)}`;
    const finalHeaders = {
      Accept: 'application/json',
      ...headers,
    };

    if (body !== undefined && !(body instanceof FormData)) {
      finalHeaders['Content-Type'] = 'application/json';
    }

    if (token) {
      finalHeaders.Authorization = `Bearer ${token}`;
    }

    try {
      return await fetch(url, {
        method,
        headers: finalHeaders,
        body:
          body === undefined
            ? undefined
            : body instanceof FormData
              ? body
              : JSON.stringify(body),
        signal,
        credentials,
      });
    } catch (err) {
      if (err?.name === 'AbortError') {
        throw err;
      }
      throw ApiError.networkError();
    }
  }

  async function request(path, options = {}) {
    const { skipAuth = false, _retried = false } = options;
    const token = skipAuth ? null : getAccessToken();

    let response = await executeFetch(path, options, token);

    // Intento único de renovación transparente ante 401
    if (response.status === 401 && !skipAuth && !_retried) {
      try {
        const refreshed = await refreshAccessToken();
        response = await executeFetch(path, options, refreshed.access_token);
      } catch (refreshError) {
        if (refreshError?.status === 401 || refreshError?.status === 403) {
          notifySessionExpired();
        }
        throw refreshError;
      }
    }

    if (response.status === 204) {
      return null;
    }

    const payload = await response.json().catch(() => null);

    if (!response.ok) {
      const apiErr = ApiError.fromResponse(response.status, payload, response.statusText);
      if (response.status === 401 && !skipAuth) {
        notifySessionExpired();
      }
      throw apiErr;
    }

    return payload;
  }

  return {
    request,
    get: (path, options = {}) => request(path, { ...options, method: 'GET' }),
    post: (path, body, options = {}) => request(path, { ...options, method: 'POST', body }),
    patch: (path, body, options = {}) => request(path, { ...options, method: 'PATCH', body }),
    put: (path, body, options = {}) => request(path, { ...options, method: 'PUT', body }),
    del: (path, options = {}) => request(path, { ...options, method: 'DELETE' }),
  };
}