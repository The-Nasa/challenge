import { createContext, useCallback, useContext, useState } from 'react';
import { CheckCircle2, AlertTriangle, XCircle, Info, X } from 'lucide-react';

const ToastContext = createContext(null);

const TONE_MAP = {
  success: {
    wrapper: 'bg-emerald-950 text-emerald-50 border-emerald-700/80',
    icon: CheckCircle2,
    iconColor: 'text-emerald-400',
  },
  error: {
    wrapper: 'bg-red-950 text-red-50 border-red-700/80',
    icon: XCircle,
    iconColor: 'text-red-400',
  },
  warning: {
    wrapper: 'bg-amber-950 text-amber-50 border-amber-700/80',
    icon: AlertTriangle,
    iconColor: 'text-amber-400',
  },
  info: {
    wrapper: 'bg-obsidian-900 text-stone-50 border-slate-700',
    icon: Info,
    iconColor: 'text-coral-400',
  },
};

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    (message, type = 'info', durationMs = 4200) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { id, message, type }]);
      if (durationMs > 0) {
        setTimeout(() => removeToast(id), durationMs);
      }
      return id;
    },
    [removeToast]
  );

  const toast = {
    success: (msg, ms) => addToast(msg, 'success', ms),
    error: (msg, ms) => addToast(msg, 'error', ms ?? 5200),
    warning: (msg, ms) => addToast(msg, 'warning', ms),
    info: (msg, ms) => addToast(msg, 'info', ms),
  };

  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div
        aria-live="polite"
        aria-atomic="true"
        className="fixed top-4 right-4 z-[80] flex flex-col gap-2.5 max-w-sm w-[calc(100vw-2rem)] pointer-events-none"
      >
        {toasts.map((item) => {
          const tone = TONE_MAP[item.type] || TONE_MAP.info;
          const Icon = tone.icon;
          return (
            <div
              key={item.id}
              role="status"
              className={`pointer-events-auto flex items-start gap-3 px-4 py-3 rounded-xl border shadow-elevated transition-all ${tone.wrapper}`}
            >
              <Icon className={`w-5 h-5 shrink-0 mt-0.5 ${tone.iconColor}`} />
              <p className="text-sm font-medium leading-snug flex-1">{item.message}</p>
              <button
                type="button"
                onClick={() => removeToast(item.id)}
                aria-label="Cerrar notificación"
                className="p-0.5 rounded-lg hover:bg-white/10 transition-colors"
              >
                <X className="w-4 h-4 opacity-75" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error('useToast debe usarse dentro de ToastProvider');
  }
  return ctx;
}
