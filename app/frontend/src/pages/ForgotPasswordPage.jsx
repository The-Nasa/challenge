import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Copy, KeyRound, Mail, UtensilsCrossed } from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../components/Toast';

export default function ForgotPasswordPage() {
  const toast = useToast();
  const [email, setEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const data = await api.post('/api/v1/auth/forgot-password', {
        email: email.trim().toLowerCase(),
      });
      setResult(data);
    } catch (err) {
      setError(err.message || 'No se pudo procesar la solicitud.');
    } finally {
      setSubmitting(false);
    }
  };

  const copyToken = async () => {
    if (!result?.demo_reset_token) return;
    try {
      await navigator.clipboard.writeText(result.demo_reset_token);
      toast.success('Token copiado al portapapeles.');
    } catch {
      toast.info('Copia el token manualmente.');
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-gradient-to-br from-brand-50 via-white to-slate-100 px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-600 text-white shadow-lg">
            <UtensilsCrossed className="h-7 w-7" />
          </div>
          <h1 className="text-xl font-extrabold text-slate-900">Recuperar contraseña</h1>
          <p className="mt-1 text-sm text-slate-500">
            Te enviaremos las instrucciones a tu correo registrado
          </p>
        </div>

        <div className="card p-6 sm:p-8">
          {!result ? (
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
                  {error}
                </div>
              )}

              <div>
                <label htmlFor="forgot-email" className="label-field">
                  Correo electrónico
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                  <input
                    id="forgot-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="operador@pension.local"
                    className="input-field pl-10"
                  />
                </div>
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
                {submitting ? 'Enviando...' : 'Solicitar recuperación'}
              </button>
            </form>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-900">
                <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                <p className="text-sm font-medium">{result.message}</p>
              </div>

              {result.demo_reset_token && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
                  <div className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-amber-800">
                    <KeyRound className="h-4 w-4" />
                    Enlace de demostración (SMTP no configurado)
                  </div>
                  <p className="mb-2 text-xs text-amber-800">
                    Usa el botón directo o copia este token (válido por 30 minutos):
                  </p>
                  <div className="mb-3 flex items-center gap-2 rounded-lg border border-amber-200 bg-white px-3 py-2">
                    <code className="flex-1 truncate text-xs text-slate-700">
                      {result.demo_reset_token}
                    </code>
                    <button
                      type="button"
                      onClick={copyToken}
                      className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                      title="Copiar token"
                    >
                      <Copy className="h-4 w-4" />
                    </button>
                  </div>
                  <Link
                    to={`/reset-password?token=${encodeURIComponent(result.demo_reset_token)}`}
                    className="btn-primary w-full"
                  >
                    Ir a restablecer contraseña
                  </Link>
                </div>
              )}

              <button
                type="button"
                onClick={() => {
                  setResult(null);
                  setEmail('');
                }}
                className="btn-secondary w-full"
              >
                Intentar con otro correo
              </button>
            </div>
          )}

          <div className="mt-5 border-t border-slate-100 pt-4 text-center">
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-brand-600"
            >
              <ArrowLeft className="h-4 w-4" />
              Volver a iniciar sesión
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
