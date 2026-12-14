import { useEffect, useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import Modal from './Modal';

export default function ConfirmReasonModal({
  open,
  onClose,
  onConfirm,
  title = 'Confirmar acción',
  description = '',
  confirmLabel = 'Confirmar',
  reasonLabel = 'Motivo obligatorio',
  reasonPlaceholder = 'Describe el motivo (mínimo 5 caracteres)...',
  minReasonLength = 5,
  requireReason = true,
  loading = false,
  danger = true,
}) {
  const [reason, setReason] = useState('');
  const [touched, setTouched] = useState(false);

  useEffect(() => {
    if (open) {
      setReason('');
      setTouched(false);
    }
  }, [open]);

  const trimmed = reason.trim();
  const isReasonValid = !requireReason || trimmed.length >= minReasonLength;

  const handleSubmit = (e) => {
    e.preventDefault();
    setTouched(true);
    if (!isReasonValid) return;
    onConfirm(trimmed);
  };

  return (
    <Modal
      open={open}
      onClose={loading ? undefined : onClose}
      title={title}
      maxWidth="max-w-md"
      footer={
        <>
          <button type="button" onClick={onClose} disabled={loading} className="tw-btn-secondary">
            Cancelar
          </button>
          <button
            type="submit"
            form="confirm-reason-form"
            disabled={loading || !isReasonValid}
            className={danger ? 'tw-btn-danger' : 'tw-btn-primary'}
          >
            {loading ? 'Procesando...' : confirmLabel}
          </button>
        </>
      }
    >
      <form id="confirm-reason-form" onSubmit={handleSubmit} className="space-y-4">
        {description && (
          <div className="flex items-start gap-3 p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <p className="leading-relaxed">{description}</p>
          </div>
        )}

        {requireReason && (
          <div>
            <label htmlFor="confirm-reason-input" className="tw-label">
              {reasonLabel} <span className="text-red-600">*</span>
            </label>
            <textarea
              id="confirm-reason-input"
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              onBlur={() => setTouched(true)}
              placeholder={reasonPlaceholder}
              className="tw-input resize-none"
              autoFocus
            />
            <div className="flex items-center justify-between mt-1 text-xs">
              {touched && !isReasonValid ? (
                <span className="text-red-600 font-medium">
                  Ingresa al menos {minReasonLength} caracteres.
                </span>
              ) : (
                <span className="text-slate-500">Quedará registrado en auditoría.</span>
              )}
              <span className="font-mono text-slate-400">{trimmed.length}/500</span>
            </div>
          </div>
        )}
      </form>
    </Modal>
  );
}
