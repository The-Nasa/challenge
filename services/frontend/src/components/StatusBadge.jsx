import { STATUS_STYLES } from '../utils/constants';

export default function StatusBadge({ status, labelOverride, className = '' }) {
  const key = String(status || '').toLowerCase();
  const cfg = STATUS_STYLES[key] || {
    label: labelOverride || status || '—',
    classes: 'bg-stone-100 text-stone-700 border-stone-300',
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${cfg.classes} ${className}`}
    >
      <span className="w-1.5 h-1.5 rounded-full bg-current opacity-80" />
      {labelOverride || cfg.label}
    </span>
  );
}
