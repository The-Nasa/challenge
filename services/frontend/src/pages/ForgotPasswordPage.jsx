import { useState } from 'react';
import { Link } from 'react-router-dom';
import { KeyRound, Mail, Copy, ArrowRight, ArrowLeft } from 'lucide-react';
import { authApi } from '../api/authApi';
import { useToast } from '../context/ToastContext';
import { copyToClipboard } from '../utils/format';

export default function ForgotPasswordPage() {
  const toast = useToast();
  const [email, setEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const data = await authApi.forgotPassword(email.trim().toLowerCase());
      setResult(data || { message: 'Solicitud procesada.' });
      toast.success('Solicitud de recuperación procesada');
    } catch (err) {
      toast.error(err.detail || 'No se pudo procesar la solicitud.');
    } finally {
      setSubmitting(false);
    }
  };

  const exposedToken = result?.reset_token || result?.demo_reset_token || '';

  const handleCopyToken = async () => {
    if (!exposedToken) return;
    await copyToClipboard(exposedToken);
    toast.success('Token copiado al portapapeles');
  };

  return (
    <div className="max-w-md mx-auto py-8">
      <div className="tw-card overflow-hidden shadow-elevated">
        <div className="bg-obsidian-900 text-white px-7 py-6">
          <div className="w-10 h-10 rounded-xl bg-coral-600/20 border border-coral-500/40 flex items-center justify-center mb-3">
            <KeyRound className="w-5 h-5 text-coral-400" />
          </div>
          <h1 className="text-2xl font-display font-bold">Recuperar contraseña</h1>
          <p className="text-xs text-slate-300 mt-1">
            Genera un token temporal de un solo uso (válido por 30 minutos).
          </p>
        </div>

        <div className="p-7 space-y-5">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="forgot-email" className="tw-label">
                Correo registrado
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="forgot-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="tu@correo.pe"
                  className="tw-input pl-10"
                />
              </div>
            </div>

            <button type="submit" disabled={submitting} className="w-full tw-btn-primary">
              {submitting ? 'Generando token...' : 'Solicitar recuperación'}
            </button>
          </form>

          {result && (
            <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-200 space-y-3">
              <p className="text-sm font-semibold text-emerald-900">
                {result.message || 'Si el correo existe, se generó el token de recuperación.'}
              </p>

              {exposedToken && (
                <div className="p-3 rounded-xl bg-white border border-emerald-200 space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    Token temporal (entorno demo sin SMTP)
                  </p>
                  <div className="flex items-center gap-2">
                    <code className="flex-1 text-xs font-mono bg-stone-100 px-2.5 py-2 rounded-lg break-all text-slate-800">
                      {exposedToken}
                    </code>
                    <button
                      type="button"
                      onClick={handleCopyToken}
                      className="p-2 rounded-lg border border-stone-200 hover:bg-stone-100"
                      title="Copiar token"
                    >
                      <Copy className="w-4 h-4 text-slate-600" />
                    </button>
                  </div>
                  <Link
                    to={`/restablecer-clave?token=${encodeURIComponent(exposedToken)}`}
                    className="w-full tw-btn-dark text-xs mt-1"
                  >
                    <span>Usar token y cambiar contraseña</span>
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                </div>
              )}
            </div>
          )}

          <div className="flex items-center justify-between pt-2 border-t border-stone-100 text-xs">
            <Link to="/login" className="inline-flex items-center gap-1 font-semibold text-slate-600 hover:text-slate-900">
              <ArrowLeft className="w-3.5 h-3.5" />
              Volver a login
            </Link>
            <Link to="/restablecer-clave" className="font-semibold text-coral-600 hover:text-coral-700">
              Ya tengo un token
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
