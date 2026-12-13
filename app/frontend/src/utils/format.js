export function formatCurrency(value) {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return 'S/ 0.00';
  return `S/ ${num.toLocaleString('es-PE', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatDate(isoDate) {
  if (!isoDate) return '—';
  const str = String(isoDate);
  const match = str.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (match) {
    return `${match[3]}/${match[2]}/${match[1]}`;
  }
  try {
    const d = new Date(str);
    if (Number.isNaN(d.getTime())) return str;
    return new Intl.DateTimeFormat('es-PE', {
      timeZone: 'America/Lima',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    }).format(d);
  } catch {
    return str;
  }
}

export function formatDateTime(isoTimestamp) {
  if (!isoTimestamp) return '—';
  try {
    const d = new Date(isoTimestamp);
    if (Number.isNaN(d.getTime())) return String(isoTimestamp);
    const parts = new Intl.DateTimeFormat('es-PE', {
      timeZone: 'America/Lima',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).formatToParts(d);
    const get = (type) => parts.find((p) => p.type === type)?.value || '00';
    return `${get('day')}/${get('month')}/${get('year')} ${get('hour')}:${get('minute')}`;
  } catch {
    return String(isoTimestamp);
  }
}

export function formatTime(isoTimestamp) {
  if (!isoTimestamp) return '—';
  try {
    const d = new Date(isoTimestamp);
    if (Number.isNaN(d.getTime())) return String(isoTimestamp);
    return new Intl.DateTimeFormat('es-PE', {
      timeZone: 'America/Lima',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).format(d);
  } catch {
    return String(isoTimestamp);
  }
}

export function todayLimaISO() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Lima',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const y = parts.find((p) => p.type === 'year')?.value;
  const m = parts.find((p) => p.type === 'month')?.value;
  const d = parts.find((p) => p.type === 'day')?.value;
  return `${y}-${m}-${d}`;
}

export function firstDayOfMonthLimaISO() {
  const today = todayLimaISO();
  return `${today.slice(0, 7)}-01`;
}

export function shiftDaysISO(isoDate, deltaDays) {
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
  dt.setUTCDate(dt.getUTCDate() + deltaDays);
  const yy = dt.getUTCFullYear();
  const mm = String(dt.getUTCMonth() + 1).padStart(2, '0');
  const dd = String(dt.getUTCDate()).padStart(2, '0');
  return `${yy}-${mm}-${dd}`;
}

export function getMondayOfWeekISO(isoDate) {
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
  const day = dt.getUTCDay(); // 0=Sun, 1=Mon, ...
  const diff = day === 0 ? -6 : 1 - day;
  dt.setUTCDate(dt.getUTCDate() + diff);
  const yy = dt.getUTCFullYear();
  const mm = String(dt.getUTCMonth() + 1).padStart(2, '0');
  const dd = String(dt.getUTCDate()).padStart(2, '0');
  return `${yy}-${mm}-${dd}`;
}

export function getDayNameEs(isoDate) {
  if (!isoDate) return '';
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
  const names = ['Domingo', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado'];
  return names[dt.getUTCDay()];
}

export function formatBytes(bytes) {
  const num = Number(bytes ?? 0);
  if (num < 1024) return `${num} B`;
  if (num < 1024 * 1024) return `${(num / 1024).toFixed(1)} KB`;
  return `${(num / (1024 * 1024)).toFixed(2)} MB`;
}

export function getPlanTotalServiceDays(durationType, serviceDays) {
  const table = {
    semanal: { lunes_a_viernes: 5, lunes_a_sabado: 6 },
    quincenal: { lunes_a_viernes: 10, lunes_a_sabado: 12 },
    mensual: { lunes_a_viernes: 20, lunes_a_sabado: 24 },
  };
  return table[durationType]?.[serviceDays] ?? 20;
}

export function countServiceDaysISO(fromISO, toISO, serviceDays = 'lunes_a_viernes') {
  if (!fromISO || !toISO || toISO < fromISO) return 0;
  const allowed =
    serviceDays === 'lunes_a_sabado' ? new Set([1, 2, 3, 4, 5, 6]) : new Set([1, 2, 3, 4, 5]);
  let count = 0;
  let cur = fromISO;
  let guard = 0;
  while (cur <= toISO && guard < 400) {
    const [y, m, d] = cur.split('-').map(Number);
    const dt = new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
    if (allowed.has(dt.getUTCDay())) count += 1;
    cur = shiftDaysISO(cur, 1);
    guard += 1;
  }
  return count;
}

export function calculateProrationPreview(currentSub, newPlan) {
  if (!currentSub || !newPlan) return null;
  const today = todayLimaISO();
  const serviceDays = currentSub.service_days_snapshot || currentSub.service_days || 'lunes_a_viernes';
  const remainingDays = countServiceDaysISO(today, currentSub.end_date, serviceDays);
  if (remainingDays <= 0) {
    return { remainingDays: 0, error: 'No quedan días de servicio restantes en esta suscripción.' };
  }
  const totalDays = Number(currentSub.total_service_days || 20);
  const agreedPrice = Number(currentSub.agreed_price || 0);
  const oldDaily = agreedPrice / totalDays;
  const unusedValue = Math.round(oldDaily * remainingDays * 100) / 100;

  const newPlanFullDays =
    Number(newPlan.total_service_days) ||
    getPlanTotalServiceDays(newPlan.duration_type, newPlan.service_days);
  const newDaily = Number(newPlan.price || 0) / newPlanFullDays;
  const newProratedCost = Math.round(newDaily * remainingDays * 100) / 100;
  const difference = Math.round((newProratedCost - unusedValue) * 100) / 100;

  return {
    remainingDays,
    unusedValue,
    newProratedCost,
    difference,
  };
}

export const DURATION_LABELS = {
  semanal: 'Semanal',
  quincenal: 'Quincenal',
  mensual: 'Mensual',
};

export const SERVICE_DAYS_LABELS = {
  lunes_a_viernes: 'Lunes a Viernes',
  lunes_a_sabado: 'Lunes a Sábado',
};

export const PAYMENT_METHOD_LABELS = {
  efectivo: 'Efectivo',
  yape: 'Yape',
  plin: 'Plin',
  transferencia: 'Transferencia',
  saldo_a_favor: 'Saldo a favor',
  prorrateo_plan: 'Prorrateo de plan',
};

export const NON_DELIVERY_POLICY_LABELS = {
  reponer: 'Reponer día al final del plan',
  descontar: 'Descontar (saldo a favor)',
};

export const ROLE_LABELS = {
  admin: 'Administrador',
  operador: 'Operador',
};

export const ENTITY_TYPE_LABELS = {
  payment: 'Pago',
  subscription: 'Suscripción',
  client: 'Cliente',
  plan: 'Plan',
  delivery: 'Entrega',
  user: 'Usuario',
  business: 'Negocio',
  backup: 'Respaldo',
};

export const AUDIT_ACTION_LABELS = {
  CREATE: 'Creación',
  UPDATE: 'Actualización',
  VOID: 'Anulación',
  SUSPEND: 'Suspensión',
  RENEW: 'Renovación',
  CHANGE_PLAN: 'Cambio de plan',
  CANCEL: 'Cancelación',
  ACTIVATE: 'Activación',
  DEACTIVATE: 'Desactivación',
  BACKUP_RUN: 'Respaldo ejecutado',
};

export function buildWhatsappDirectUrl(phone, text = '') {
  const clean = String(phone || '').replace(/\D/g, '');
  if (!clean) return null;
  const intl = clean.length === 9 ? `51${clean}` : clean;
  return text
    ? `https://wa.me/${intl}?text=${encodeURIComponent(text)}`
    : `https://wa.me/${intl}`;
}
