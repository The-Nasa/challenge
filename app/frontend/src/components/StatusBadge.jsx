const BADGE_MAP = {
  // Subscription states
  pendiente_pago: {
    label: 'Pendiente de pago',
    cls: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-500',
  },
  activa: {
    label: 'Activa',
    cls: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    dot: 'bg-emerald-500',
  },
  por_vencer: {
    label: 'Por vencer',
    cls: 'bg-orange-50 text-orange-800 border-orange-200',
    dot: 'bg-orange-500',
  },
  vencida: {
    label: 'Vencida',
    cls: 'bg-rose-50 text-rose-800 border-rose-200',
    dot: 'bg-rose-500',
  },
  suspendida: {
    label: 'Suspendida',
    cls: 'bg-indigo-50 text-indigo-800 border-indigo-200',
    dot: 'bg-indigo-500',
  },
  cancelada: {
    label: 'Cancelada',
    cls: 'bg-slate-100 text-slate-600 border-slate-200',
    dot: 'bg-slate-400',
  },

  // Client derived states
  activo: {
    label: 'Activo',
    cls: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    dot: 'bg-emerald-500',
  },
  suspendido: {
    label: 'Suspendido',
    cls: 'bg-indigo-50 text-indigo-800 border-indigo-200',
    dot: 'bg-indigo-500',
  },
  moroso: {
    label: 'Moroso',
    cls: 'bg-rose-50 text-rose-800 border-rose-200',
    dot: 'bg-rose-600',
  },
  sin_plan: {
    label: 'Sin plan',
    cls: 'bg-slate-100 text-slate-600 border-slate-200',
    dot: 'bg-slate-400',
  },
  inactivo: {
    label: 'Inactivo',
    cls: 'bg-slate-100 text-slate-500 border-slate-200',
    dot: 'bg-slate-400',
  },

  // Delivery states
  pendiente: {
    label: 'Pendiente',
    cls: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-500',
  },
  entregada: {
    label: 'Entregada',
    cls: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    dot: 'bg-emerald-500',
  },
  no_entregada: {
    label: 'No entregada',
    cls: 'bg-rose-50 text-rose-800 border-rose-200',
    dot: 'bg-rose-500',
  },
  reprogramada: {
    label: 'Reprogramada',
    cls: 'bg-sky-50 text-sky-800 border-sky-200',
    dot: 'bg-sky-500',
  },

  // Payments & Users
  valido: {
    label: 'Válido',
    cls: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    dot: 'bg-emerald-500',
  },
  anulado: {
    label: 'Anulado',
    cls: 'bg-rose-50 text-rose-800 border-rose-200',
    dot: 'bg-rose-500',
  },
  admin: {
    label: 'Administrador',
    cls: 'bg-brand-50 text-brand-800 border-brand-200',
    dot: 'bg-brand-600',
  },
  operador: {
    label: 'Operador',
    cls: 'bg-sky-50 text-sky-800 border-sky-200',
    dot: 'bg-sky-500',
  },
  bloqueado: {
    label: 'Bloqueado',
    cls: 'bg-rose-50 text-rose-800 border-rose-200',
    dot: 'bg-rose-600',
  },
};

export default function StatusBadge({ status, label: customLabel, size = 'sm' }) {
  const cfg = BADGE_MAP[status] || {
    label: customLabel || status || '—',
    cls: 'bg-slate-100 text-slate-700 border-slate-200',
    dot: 'bg-slate-400',
  };
  const sizeCls = size === 'xs' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs';

  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border font-semibold ${sizeCls} ${cfg.cls}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
      {customLabel || cfg.label}
    </span>
  );
}
