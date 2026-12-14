import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Lock, Mail, ArrowRight, ShieldAlert, AlertTriangle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export default function LoginPage() {
  const { login, sessionMessage, clearSessionMessage } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [lockedMsg, setLockedMsg] = useState('');

  const from = location.state?.from;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setLockedMsg('');
    clearSessionMessage();
    setSubmitting(true);

    try {
      const res = await login(email.trim().toLowerCase(), password);
      toast.success(`¡Bienvenido, ${res.user.full_name}!`);
      if (from) {
        navigate(from, { replace: true });
      } else if (res.user.role === 'validador') {
        navigate('/validador', { replace: true });
      } else if (res.user.role === 'admin' || res.user.role === 'organizador') {
        navigate('/dashboard', { replace: true });
      } else {
        navigate('/mis-entradas', { replace: true });
      }
    } catch (err) {
      if (err.status === 423) {
        setLockedMsg(
          err.detail ||
            'Tu cuenta fue bloqueada temporalmente por 15 minutos tras 5 intentos fallidos.'
        );
      } else {
        setErrorMsg(err.detail || 'Correo o contraseña incorrectos.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto py-6 sm:py-12">
      <div className="tw-card overflow-hidden shadow-elevated">
        <div className="bg-obsidian-900 text-white px-7 py-6">
          <p className="text-xs font-mono uppercase tracking-widest text-coral-400">
            Acceso TicketWave
          </p>
          <h1 className="text-2xl font-display font-bold mt-1">Inicia sesión en tu cuenta</h1>
          <p className="text-xs text-slate-300 mt-1">
            Accede a tus entradas QR, reservas activas o panel de gestión.
          </p>
        </div>

        <div className="p-7 space-y-5">
          {sessionMessage && (
            <div className="flex items-start gap-3 p-3.5 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-sm">
              <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
              <p className="font-medium">{sessionMessage}</p>
            </div>
          )}

          {lockedMsg && (
            <div
              role="alert"
              className="flex items-start gap-3 p-4 rounded-xl bg-red-50 border-2 border-red-300 text-red-900 text-sm"
            >
              <ShieldAlert className="w-6 h-6 text-red-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-display font-bold text-red-800">
                  Cuenta bloqueada temporalmente (HTTP 423)
                </p>
                <p className="mt-1 leading-snug">{lockedMsg}</p>
                <p className="mt-1.5 text-xs text-red-700">
                  Espera a que concluya el bloqueo de 15 minutos o solicita el desbloqueo al
                  administrador.
                </p>
              </div>
            </div>
          )}

          {errorMsg && (
            <div
              role="alert"
              className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm font-medium"
            >
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="tw-label">
                Correo electrónico
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="login-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="correo@ejemplo.com"
                  className="tw-input pl-10"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label htmlFor="login-password" className="tw-label mb-0">
                  Contraseña
                </label>
                <Link
                  to="/recuperar-clave"
                  className="text-xs font-semibold text-coral-600 hover:text-coral-700"
                >
                  ¿Olvidaste tu clave?
                </Link>
              </div>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="login-password"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="tw-input pl-10"
                />
              </div>
            </div>

            <button type="submit" disabled={submitting} className="w-full tw-btn-primary">
              <span>{submitting ? 'Ingresando...' : 'Iniciar sesión'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>

          <p className="text-center text-sm text-slate-600 pt-2 border-t border-stone-100">
            ¿Aún no tienes cuenta?{' '}
            <Link to="/registro" className="font-bold text-coral-600 hover:text-coral-700">
              Regístrate gratis
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
