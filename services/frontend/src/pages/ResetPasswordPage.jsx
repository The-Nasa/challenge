import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ShieldCheck, ArrowLeft } from 'lucide-react';
import { authApi } from '../api/authApi';
import { useToast } from '../context/ToastContext';
import { validatePasswordStrength } from '../utils/format';

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [token, setToken] = useState(() => searchParams.get('token') || '');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const passOk = validatePasswordStrength(newPassword);
  const matchOk = newPassword === confirmPassword && confirmPassword.length > 0;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    if (!passOk) {
      setErrorMsg('La contraseña debe tener al menos 8 caracteres, incluyendo letras y números.');
      return;
    }
    if (!matchOk) {
      setErrorMsg('Las contraseñas no coinciden.');
      return;
    }

    setSubmitting(true);
    try {
      await authApi.resetPassword({
        token: token.trim(),
        new_password: newPassword,
      });
      toast.success('Contraseña actualizada. Inicia sesión con tu nueva clave.');
      navigate('/login', { replace: true });
    } catch (err) {
      setErrorMsg(err.detail || 'El token es inválido, expiró o ya fue utilizado.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto py-8">
      <div className="tw-card overflow-hidden shadow-elevated">
        <div className="bg-obsidian-900 text-white px-7 py-6">
          <div className="w-10 h-10 rounded-xl bg-emerald-500/20 border border-emerald-400/30 flex items-center justify-center mb-3">
            <ShieldCheck className="w-5 h-5 text-emerald-400" />
          </div>
          <h1 className="text-2xl font-display font-bold">Restablecer contraseña</h1>
          <p className="text-xs text-slate-300 mt-1">
            Al cambiar tu clave se revocarán todas tus sesiones activas anteriores.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="p-7 space-y-4">
          {errorMsg && (
            <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm font-medium">
              {errorMsg}
            </div>
          )}

          <div>
            <label htmlFor="reset-token" className="tw-label">
              Token de recuperación
            </label>
            <input
              id="reset-token"
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Pega aquí tu token temporal"
              className="tw-input font-mono text-xs"
            />
          </div>

          <div>
            <label htmlFor="reset-pass" className="tw-label">
              Nueva contraseña
            </label>
            <input
              id="reset-pass"
              type="password"
              required
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Mínimo 8 caracteres (letras y números)"
              className="tw-input"
            />
          </div>

          <div>
            <label htmlFor="reset-confirm" className="tw-label">
              Confirmar nueva contraseña
            </label>
            <input
              id="reset-confirm"
              type="password"
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Repite tu nueva contraseña"
              className="tw-input"
            />
          </div>

          <button type="submit" disabled={submitting} className="w-full tw-btn-primary">
            {submitting ? 'Actualizando...' : 'Guardar nueva contraseña'}
          </button>

          <div className="pt-2 border-t border-stone-100">
            <Link
              to="/login"
              className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600 hover:text-slate-900"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Volver a iniciar sesión
            </Link>
          </div>
        </form>
      </div>
    </div>
  );
}
