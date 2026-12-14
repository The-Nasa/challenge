export const PERU_TIMEZONE = 'America/Lima';

export function formatCurrency(value) {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return 'S/ 0.00';
  return `S/ ${num.toLocaleString('es-PE', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatDatePE(isoString) {
  if (!isoString) return '—';
  try {
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return String(isoString);
    const parts = new Intl.DateTimeFormat('es-PE', {
      timeZone: PERU_TIMEZONE,
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    }).formatToParts(date);
    const d = parts.find((p) => p.type === 'day')?.value || '01';
    const m = parts.find((p) => p.type === 'month')?.value || '01';
    const y = parts.find((p) => p.type === 'year')?.value || '2026';
    return `${d}/${m}/${y}`;
  } catch {
    return String(isoString);
  }
}

export function formatDateTimePE(isoString, includeSeconds = false) {
  if (!isoString) return '—';
  // If backend already formatted dd/mm/yyyy HH:MM(:SS), return as-is
  if (typeof isoString === 'string' && /^\d{2}\/\d{2}\/\d{4}/.test(isoString)) {
    return isoString;
  }
  try {
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return String(isoString);
    const datePart = formatDatePE(isoString);
    const timePart = new Intl.DateTimeFormat('es-PE', {
      timeZone: PERU_TIMEZONE,
      hour: '2-digit',
      minute: '2-digit',
      ...(includeSeconds ? { second: '2-digit' } : {}),
      hour12: false,
    }).format(date);
    return `${datePart} ${timePart}`;
  } catch {
    return String(isoString);
  }
}

export function formatTimeOnlyPE(isoString) {
  if (!isoString) return '—';
  try {
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return '';
    return new Intl.DateTimeFormat('es-PE', {
      timeZone: PERU_TIMEZONE,
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).format(date);
  } catch {
    return '';
  }
}

export function toLimaDateTimeLocalInput(isoString) {
  if (!isoString) return '';
  try {
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return '';
    const parts = new Intl.DateTimeFormat('en-CA', {
      timeZone: PERU_TIMEZONE,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).formatToParts(date);
    const get = (t) => parts.find((p) => p.type === t)?.value || '00';
    return `${get('year')}-${get('month')}-${get('day')}T${get('hour')}:${get('minute')}`;
  } catch {
    return '';
  }
}

export function limaLocalInputToIso(localValue) {
  if (!localValue) return null;
  // Append Lima UTC-5 offset so backend receives exact America/Lima instant
  if (localValue.includes('Z') || /[+-]\d{2}:\d{2}$/.test(localValue)) {
    return localValue;
  }
  return `${localValue}:00-05:00`;
}

export function validateDni(dni) {
  return /^\d{8}$/.test(String(dni || '').trim());
}

export function validatePhone(phone) {
  return /^\d{9}$/.test(String(phone || '').trim());
}

export function validateRuc(ruc) {
  return /^\d{11}$/.test(String(ruc || '').trim());
}

export function validatePasswordStrength(password) {
  const value = String(password || '');
  return value.length >= 8 && /[A-Za-z]/.test(value) && /\d/.test(value);
}

export async function copyToClipboard(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // fallback below
  }
  try {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.focus();
    textarea.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(textarea);
    return ok;
  } catch {
    return false;
  }
}

export function extractErrorMessage(err, fallback = 'Ocurrió un error inesperado') {
  if (!err) return fallback;
  if (typeof err === 'string') return err;
  if (typeof err.detail === 'string' && err.detail.trim()) return err.detail;
  if (Array.isArray(err.detail) && err.detail.length > 0) {
    const first = err.detail[0];
    return first?.msg || first?.message || fallback;
  }
  if (typeof err.message === 'string' && err.message.trim()) return err.message;
  return fallback;
}
