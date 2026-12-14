const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';
export const TOKEN_STORAGE_KEY = 'tw_access_token';

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
    this.detail = data?.detail ?? data?.message ?? message;
  }
}

export function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

export function setStoredToken(token) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage quota issues
  }
}

export function buildQueryString(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      qs.set(key, String(value));
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : '';
}

function handleUnauthorizedIfNeeded(url, suppressAuthRedirect) {
  if (suppressAuthRedirect) return;
  const isLoginEndpoint = url.includes('/api/auth/login');
  if (!isLoginEndpoint && getStoredToken()) {
    setStoredToken('');
    window.dispatchEvent(
      new CustomEvent('tw:session-expired', {
        detail: { message: 'Tu sesión expiró por inactividad o fue cerrada' },
      })
    );
  }
}

export async function apiRequest(path, options = {}) {
  const {
    method = 'GET',
    body,
    headers = {},
    suppressAuthRedirect = false,
    signal,
  } = options;

  const isFormData = body instanceof FormData;
  const token = getStoredToken();
  const reqHeaders = {
    Accept: 'application/json',
    ...(!isFormData && body !== undefined ? { 'Content-Type': 'application/json' } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...headers,
  };

  const url = `${API_BASE_URL}${path}`;
  const response = await fetch(url, {
    method,
    headers: reqHeaders,
    body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
    signal,
  });

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get('content-type') || '';
  const data = contentType.includes('application/json')
    ? await response.json().catch(() => null)
    : await response.text().catch(() => null);

  if (!response.ok) {
    if (response.status === 401) {
      handleUnauthorizedIfNeeded(path, suppressAuthRedirect);
    }
    const detail =
      typeof data === 'object' && data !== null
        ? typeof data.detail === 'string'
          ? data.detail
          : Array.isArray(data.detail)
          ? data.detail[0]?.msg || 'Error de validación en los datos enviados'
          : data.message || `Error HTTP ${response.status}`
        : typeof data === 'string' && data.trim()
        ? data
        : `Error HTTP ${response.status}`;

    throw new ApiError(detail, response.status, data);
  }

  return data;
}

export async function fetchBlob(path) {
  const token = getStoredToken();
  const url = `${API_BASE_URL}${path}`;
  const response = await fetch(url, {
    method: 'GET',
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });

  if (!response.ok) {
    if (response.status === 401) {
      handleUnauthorizedIfNeeded(path, false);
    }
    const text = await response.text().catch(() => '');
    let parsed = null;
    try {
      parsed = JSON.parse(text);
    } catch {
      // plain text
    }
    throw new ApiError(
      parsed?.detail || `No se pudo descargar el archivo (HTTP ${response.status})`,
      response.status,
      parsed
    );
  }

  return response.blob();
}

export async function downloadBlob(path, filename) {
  const blob = await fetchBlob(path);
  const blobUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = blobUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(blobUrl), 2500);
}

export async function fetchBlobObjectUrl(path) {
  const blob = await fetchBlob(path);
  return URL.createObjectURL(blob);
}
