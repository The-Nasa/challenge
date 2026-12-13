import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  Eye,
  EyeOff,
  Lock,
  Mail,
  ShieldAlert,
  UtensilsCrossed,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../api/client';

export default function LoginPage() {
  const { login, isAuthenticated, isAdmin, sessionExpiredMessage, clearExpiredMessage } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPass, setShowPass] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [isLocked, setIsLocked] = useState(false);
  const [business, setBusiness] = useState(null);
  const [logoError, setLogoError] = useState(false);

  useEffect(() => {
    if (isAuthenticated) {
      navigate(isAdmin ? '/' : '/entregas', { replace: true });
    }
  }, [isAuthenticated, isAdmin, navigate]);

  useEffect(() => {
    api
      .get('/api/v1/business/public', undefined, { skipAuthRedirect: true })
      .then((data) => setBusiness(data))
      .catch(() => {});
  }, []);

  const expiredNotice =
    sessionExpiredMessage ||
    (searchParams.get('expired') === '1'
      ? 'Tu sesión expiró por inactividad. Inicia sesión nuevamente.'
      : '');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setIsLocked(false);
    clearExpiredMessage();
    setSubmitting(true);
    try {
      const data = await login(email, password);
      const role = data?.user?.role;
      navigate(role === 'admin' ? '/' : '/entregas', { replace: true });
    } catch (err) {
      if (err.status === 423 || err.code === 'ACCOUNT_LOCKED') {
        setIsLocked(true);
      }
      setError(err.message || 'Credenciales inválidas.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-gradient-to-br from-brand-50 via-white to-slate-100 px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-16 w-16 items-center justify-center overflow-hidden rounded-2xl bg-brand-600 text-white shadow-lg shadow-brand-600/20">
            {business?.logo_url && !logoError ? (
              <img
                src={business.logo_url}
                alt={business.business_name}
                onError={() => setLogoError(true)}
                className="h-full w-full object-cover bg-white"
              />
            ) : (
              <UtensilsCrossed className="h-8 w-8" />
            )}
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            {business?.business_name || 'Pensión de Comidas'}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Sistema de gestión de suscripciones, pagos y entregas
          </p>
        </div>

        <div className="card p-6 sm:p-8">
          <h2 className="mb-5 text-lg font-bold text-slate-900">Iniciar sesión</h2>

          {expiredNotice && (
            <div className="mb-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <span>{expiredNotice}</span>
            </div>
          )}

          {error && (
            <div
              className={`mb-4 flex items-start gap-2.5 rounded-xl border p-3 text-sm ${
                isLocked
                  ? 'border-rose-300 bg-rose-50 text-rose-900'
                  : 'border-rose-200 bg-rose-50 text-rose-800'
              }`}
            >
              {isLocked ? (
                <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
              ) : (
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
              )}
              <div>
                {isLocked && <p className="font-bold">Cuenta bloqueada temporalmente</p>}
                <p>{error}</p>
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="label-field">
                Correo electrónico
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="login-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="usuario@pension.local"
                  className="input-field pl-10"
                />
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className="label-field">
                Contraseña
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="login-password"
                  type={showPass ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="input-field pl-10 pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPass((v) => !v)}
                  className="absolute right-3 top-2.5 rounded-lg p-1 text-slate-400 hover:text-slate-600"
                  aria-label="Mostrar u ocultar contraseña"
                >
                  {showPass ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-end">
              <Link
                to="/forgot-password"
                className="text-xs font-semibold text-brand-600 hover:text-brand-700 hover:underline"
              >
                ¿Olvidaste tu contraseña?
              </Link>
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
              {submitting ? 'Ingresando...' : 'Ingresar al sistema'}
            </button>
          </form>
        </div>

        <div className="mt-5 text-center">
          <Link
            to="/menu-hoy"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50"
          >
            <UtensilsCrossed className="h-4 w-4 text-brand-600" />
            Ver menú público del día
          </Link>
        </div>
      </div>
    </div>
  );
}
