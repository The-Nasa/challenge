import { useState } from 'react';
import { Link2, Check } from 'lucide-react';
import { copyToClipboard } from '../utils/format';
import { useToast } from '../context/ToastContext';

/**
 * RF-14: Botón para copiar enlace público del evento al portapapeles.
 */
export default function ShareLinkButton({
  eventId,
  eventTitle,
  variant = 'secondary',
  className = '',
  compact = false,
}) {
  const [copied, setCopied] = useState(false);
  const toast = useToast();

  const handleCopy = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    const shareUrl = `${window.location.origin}/eventos/${eventId}`;

    const ok = await copyToClipboard(shareUrl);
    if (ok) {
      setCopied(true);
      toast.success('¡Enlace copiado al portapapeles!');
      setTimeout(() => setCopied(false), 2400);
      return;
    }

    if (typeof navigator !== 'undefined' && navigator.share) {
      try {
        await navigator.share({
          title: eventTitle || 'Evento en TicketWave',
          url: shareUrl,
        });
        return;
      } catch {
        // user cancelled share sheet
      }
    }
    toast.error('No se pudo copiar el enlace automáticamente.');
  };

  const baseStyles =
    variant === 'dark'
      ? 'bg-white/10 text-white border-white/20 hover:bg-white/20'
      : 'bg-white text-slate-700 border-stone-300 hover:bg-stone-50 hover:border-stone-400';

  return (
    <button
      type="button"
      onClick={handleCopy}
      title="Copiar enlace público del evento"
      aria-label="Copiar enlace del evento"
      className={`inline-flex items-center justify-center gap-1.5 rounded-xl border font-semibold transition-all active:scale-[0.98] ${
        compact ? 'min-h-[38px] px-3 py-1.5 text-xs' : 'min-h-[44px] px-4 py-2 text-sm'
      } ${baseStyles} ${className}`}
    >
      {copied ? (
        <>
          <Check className="w-4 h-4 text-emerald-500 shrink-0" />
          <span>¡Enlace copiado!</span>
        </>
      ) : (
        <>
          <Link2 className="w-4 h-4 shrink-0" />
          <span>Copiar enlace</span>
        </>
      )}
    </button>
  );
}
