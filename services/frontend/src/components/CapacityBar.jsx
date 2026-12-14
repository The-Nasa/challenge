export default function CapacityBar({
  available = 0,
  total = 0,
  occupied,
  mode = 'availability', // 'availability' | 'attendance'
  compact = false,
}) {
  const safeTotal = Math.max(0, Number(total) || 0);
  const used =
    occupied !== undefined
      ? Math.max(0, Number(occupied) || 0)
      : Math.max(0, safeTotal - Math.max(0, Number(available) || 0));
  const pct = safeTotal > 0 ? Math.min(100, Math.round((used / safeTotal) * 100)) : 0;
  const remaining = Math.max(0, safeTotal - used);

  let barColor = 'bg-emerald-500';
  let statusText = `${remaining} disponibles`;
  let textColor = 'text-emerald-700';

  if (mode === 'attendance') {
    barColor = pct >= 85 ? 'bg-coral-600' : pct >= 50 ? 'bg-emerald-600' : 'bg-obsidian-900';
    statusText = `${used} / ${safeTotal} ingresaron (${pct}%)`;
    textColor = 'text-slate-700';
  } else {
    if (remaining <= 0 || safeTotal === 0) {
      barColor = 'bg-rose-600';
      statusText = 'Aforo completo';
      textColor = 'text-rose-700';
    } else if (pct >= 80) {
      barColor = 'bg-coral-600';
      statusText = `Últimos ${remaining} cupos`;
      textColor = 'text-coral-700';
    } else if (pct >= 50) {
      barColor = 'bg-amber-500';
      statusText = `${remaining} entradas disponibles`;
      textColor = 'text-amber-700';
    } else {
      statusText = `${remaining} entradas disponibles`;
    }
  }

  return (
    <div className={compact ? 'space-y-1' : 'space-y-1.5'}>
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className={`font-semibold ${textColor}`}>{statusText}</span>
        <span className="font-mono tabular-nums text-slate-500">{pct}%</span>
      </div>
      <div className="w-full h-2 rounded-full bg-stone-200 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ease-out ${barColor}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
