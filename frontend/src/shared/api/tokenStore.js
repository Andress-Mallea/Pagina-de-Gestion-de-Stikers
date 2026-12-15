// El access_token RS256 vive EXCLUSIVAMENTE en memoria JS (nunca en localStorage)
// para reducir la superficie ante XSS. La persistencia entre recargas depende de la
// cookie HttpOnly refresh_token gestionada por Django (/api/auth/refresh).
let accessToken = null;
let onUnauthorizedHandler = null;

export function getAccessToken() {
  return accessToken;
}

export function setAccessToken(token) {
  accessToken = token || null;
}

export function clearAccessToken() {
  accessToken = null;
}

export function registerUnauthorizedHandler(handler) {
  onUnauthorizedHandler = handler;
  return () => {
    if (onUnauthorizedHandler === handler) {
      onUnauthorizedHandler = null;
    }
  };
}

export function notifySessionExpired() {
  clearAccessToken();
  if (onUnauthorizedHandler) {
    onUnauthorizedHandler();
  }
}