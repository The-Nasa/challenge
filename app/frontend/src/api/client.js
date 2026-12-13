const TOKEN_KEY = 'pension_token';
const USER_KEY = 'pension_user';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredSession(token, user) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearStoredSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export class ApiError extends Error {
  constructor(message, status, code = null, data = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.data = data;
  }
}

function extractErrorMessage(data, fallbackStatus) {
  if (!data) {
    if (fallbackStatus === 401) return 'Tu sesión ha expirado. Inicia sesión nuevamente.';
    if (fallbackStatus === 403) return 'No tienes permisos para realizar esta acción.';
    if (fallbackStatus === 404) return 'Recurso no encontrado.';
    return 'Ocurrió un error al comunicarse con el servidor.';
  }
  if (typeof data.detail === 'string') return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail
      .map((err) => {
        const loc = Array.isArray(err.loc) ? err.loc[err.loc.length - 1] : '';
        return loc ? `${loc}: ${err.msg}` : err.msg;
      })
      .join(' • ');
  }
  if (typeof data.message === 'string') return data.message;
  return 'Ocurrió un error inesperado.';
}

function buildUrl(path, params) {
  if (!params) return path;
  const search = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      search.append(k, String(v));
    }
  });
  const qs = search.toString();
  return qs ? `${path}${path.includes('?') ? '&' : '?'}${qs}` : path;
}

const PUBLIC_AUTH_PATHS = [
  '/api/v1/auth/login',
  '/api/v1/auth/forgot-password',
  '/api/v1/auth/reset-password',
];

async function request(method, path, { params, body, isFormData = false, skipAuthRedirect = false } = {}) {
  const url = buildUrl(path, params);
  const headers = {};
  const token = getStoredToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (body !== undefined && !isFormData) {
    headers['Content-Type'] = 'application/json';
  }

  let response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError('No se pudo conectar con el servidor. Verifica tu conexión.', 0, 'NETWORK_ERROR');
  }

  const contentType = response.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const data = isJson ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    const isAuthEndpoint = PUBLIC_AUTH_PATHS.some((p) => path.startsWith(p));
    if (response.status === 401 && !isAuthEndpoint && !skipAuthRedirect) {
      clearStoredSession();
      window.dispatchEvent(
        new CustomEvent('auth:expired', {
          detail: { message: extractErrorMessage(data, 401), code: data?.code },
        })
      );
    }
    throw new ApiError(
      extractErrorMessage(data, response.status),
      response.status,
      data?.code || null,
      data
    );
  }

  return data;
}

async function fetchBinary(path, params) {
  const url = buildUrl(path, params);
  const headers = {};
  const token = getStoredToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(url, { method: 'GET', headers });
  if (!response.ok) {
    const contentType = response.headers.get('content-type') || '';
    const data = contentType.includes('application/json')
      ? await response.json().catch(() => null)
      : null;
    if (response.status === 401) {
      clearStoredSession();
      window.dispatchEvent(
        new CustomEvent('auth:expired', {
          detail: { message: extractErrorMessage(data, 401) },
        })
      );
    }
    throw new ApiError(extractErrorMessage(data, response.status), response.status, data?.code, data);
  }

  const blob = await response.blob();
  const disposition = response.headers.get('content-disposition') || '';
  const filenameMatch = disposition.match(/filename="?([^"]+)"?/i);
  const serverFilename = filenameMatch ? filenameMatch[1] : null;
  return { blob, serverFilename, contentType: response.headers.get('content-type') || '' };
}

export const api = {
  get: (path, params, opts = {}) => request('GET', path, { params, ...opts }),
  post: (path, body, opts = {}) => request('POST', path, { body, ...opts }),
  put: (path, body, opts = {}) => request('PUT', path, { body, ...opts }),
  patch: (path, body, opts = {}) => request('PATCH', path, { body, ...opts }),
  upload: (path, formData, opts = {}) =>
    request('POST', path, { body: formData, isFormData: true, ...opts }),

  async downloadFile(path, { params, fallbackFilename = 'archivo' } = {}) {
    const { blob, serverFilename } = await fetchBinary(path, params);
    const objectUrl = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = objectUrl;
    a.download = serverFilename || fallbackFilename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(objectUrl), 10000);
  },

  async openPdf(path, { params, fallbackFilename = 'documento.pdf' } = {}) {
    const { blob, serverFilename } = await fetchBinary(path, params);
    const objectUrl = URL.createObjectURL(blob);
    const win = window.open(objectUrl, '_blank', 'noopener,noreferrer');
    if (!win) {
      const a = document.createElement('a');
      a.href = objectUrl;
      a.download = serverFilename || fallbackFilename;
      document.body.appendChild(a);
      a.click();
      a.remove();
    }
    setTimeout(() => URL.revokeObjectURL(objectUrl), 60000);
  },

  async fetchBlobUrl(path) {
    const { blob } = await fetchBinary(path);
    return URL.createObjectURL(blob);
  },
};
