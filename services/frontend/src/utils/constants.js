export const EVENT_CATEGORIES = [
  { value: 'concierto', label: 'Concierto', gradient: 'from-obsidian-900 via-slate-800 to-coral-700' },
  { value: 'conferencia', label: 'Conferencia', gradient: 'from-slate-900 via-zinc-800 to-amber-700' },
  { value: 'teatro', label: 'Teatro', gradient: 'from-stone-900 via-rose-950 to-coral-700' },
  { value: 'deporte', label: 'Deporte', gradient: 'from-slate-900 via-emerald-950 to-emerald-700' },
  { value: 'feria', label: 'Feria', gradient: 'from-zinc-900 via-amber-950 to-orange-600' },
];

export const PAYMENT_METHODS = [
  { value: 'yape', label: 'Yape', hint: 'Transferencia rápida con código de operación', requiresVoucherHint: true },
  { value: 'plin', label: 'Plin', hint: 'Pago inmediato interbancario con constancia', requiresVoucherHint: true },
  { value: 'tarjeta', label: 'Tarjeta', hint: 'Débito o crédito — ingresa nro. de autorización', requiresVoucherHint: false },
  { value: 'transferencia', label: 'Transferencia', hint: 'BCP / Interbank / BBVA / Scotiabank', requiresVoucherHint: true },
];

export const USER_ROLES = [
  { value: 'comprador', label: 'Comprador' },
  { value: 'organizador', label: 'Organizador' },
  { value: 'validador', label: 'Validador' },
  { value: 'admin', label: 'Administrador' },
];

export const STATUS_STYLES = {
  // Event statuses
  borrador: { label: 'Borrador', classes: 'bg-stone-100 text-stone-700 border-stone-300' },
  publicado: { label: 'Publicado', classes: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  agotado: { label: 'Agotado', classes: 'bg-rose-50 text-rose-800 border-rose-200' },
  finalizado: { label: 'Finalizado', classes: 'bg-slate-100 text-slate-700 border-slate-300' },
  cancelado: { label: 'Cancelado', classes: 'bg-red-50 text-red-800 border-red-200' },

  // Order statuses
  pendiente_pago: { label: 'Pendiente de pago', classes: 'bg-amber-50 text-amber-800 border-amber-300' },
  pagada: { label: 'Pagada', classes: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  expirada: { label: 'Expirada', classes: 'bg-stone-100 text-stone-600 border-stone-300' },
  cancelada: { label: 'Cancelada', classes: 'bg-red-50 text-red-800 border-red-200' },
  reembolsada: { label: 'Reembolsada', classes: 'bg-rose-50 text-rose-800 border-rose-200' },

  // Ticket statuses
  emitido: { label: 'Válido / Emitido', classes: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  usado: { label: 'Ingresado', classes: 'bg-slate-900 text-white border-slate-900' },
  reembolsado: { label: 'Reembolsado', classes: 'bg-rose-50 text-rose-800 border-rose-200' },

  // Payment statuses
  confirmado: { label: 'Confirmado', classes: 'bg-emerald-50 text-emerald-800 border-emerald-200' },

  // Roles
  admin: { label: 'Admin', classes: 'bg-obsidian-900 text-white border-obsidian-900' },
  organizador: { label: 'Organizador', classes: 'bg-coral-50 text-coral-700 border-coral-200' },
  validador: { label: 'Validador', classes: 'bg-amber-50 text-amber-800 border-amber-300' },
  comprador: { label: 'Comprador', classes: 'bg-stone-100 text-slate-700 border-stone-300' },

  // Generic booleans
  activo: { label: 'Activo', classes: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  inactivo: { label: 'Inactivo', classes: 'bg-stone-100 text-stone-600 border-stone-300' },
  bloqueado: { label: 'Bloqueado', classes: 'bg-red-50 text-red-800 border-red-300' },
};

export function getCategoryMeta(category) {
  return (
    EVENT_CATEGORIES.find((c) => c.value === category) || {
      value: category || 'evento',
      label: category ? category.charAt(0).toUpperCase() + category.slice(1) : 'Evento',
      gradient: 'from-obsidian-900 via-slate-800 to-coral-700',
    }
  );
}

export function getPaymentMethodLabel(method) {
  return PAYMENT_METHODS.find((m) => m.value === method)?.label || method || '—';
}
