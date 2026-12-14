import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { UserPlus, CheckCircle2, XCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { validateDni, validatePasswordStrength, validatePhone } from '../utils/format';

export default function RegisterPage() {
  const { register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: '',
    dni: '',
    phone: '',
    email: '',
    password: '',
  });
  const [touched, setTouched] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const updateField = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const dniOk = validateDni(form.dni);
  const phoneOk = validatePhone(form.phone);
  const passOk = validatePasswordStrength(form.password);
  const nameOk = form.full_name.trim().length >= 3;

  const canSubmit = nameOk && dniOk && phoneOk && passOk && form.email.includes('@');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setTouched({ full_name: true, dni: true, phone: true, email: true, password: true });
    if (!canSubmit) return;

    setSubmitting(true);
    setErrorMsg('');
    try {
      await register({
        full_name: form.full_name.trim(),
        dni: form.dni.trim(),
        phone: form.phone.trim(),
        email: form.email.trim().toLowerCase(),
        password: form.password,
      });
      toast.success('¡Cuenta creada con éxito! Ya puedes reservar tus entradas.');
      navigate('/', { replace: true });
    } catch (err) {
      setErrorMsg(err.detail || 'No se pudo completar el registro.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-lg mx-auto py-6 sm:py-10">
      <div className="tw-card overflow-hidden shadow-elevated">
        <div className="bg-obsidian-900 text-white px-7 py-6">
          <p className="text-xs font-mono uppercase tracking-widest text-coral-400">
            Registro de Comprador
          </p>
          <h1 className="text-2xl font-display font-bold mt-1">Crea tu cuenta TicketWave</h1>
          <p className="text-xs text-slate-300 mt-1">
            Guarda tus entradas QR, boletas PDF y reservas en un solo lugar.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="p-7 space-y-4">
          {errorMsg && (
            <div
              role="alert"
              className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm font-medium"
            >
              {errorMsg}
            </div>
          )}

          <div>
            <label htmlFor="reg-name" className="tw-label">
              Nombre completo
            </label>
            <input
              id="reg-name"
              type="text"
              required
              value={form.full_name}
              onChange={(e) => updateField('full_name', e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, full_name: true }))}
              placeholder="Ej. María Fernanda Quispe"
              className="tw-input"
            />
            {touched.full_name && !nameOk && (
              <p className="text-xs text-red-600 mt-1">Ingresa al menos 3 caracteres.</p>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="reg-dni" className="tw-label">
                DNI (8 dígitos)
              </label>
              <input
                id="reg-dni"
                type="text"
                inputMode="numeric"
                maxLength={8}
                required
                value={form.dni}
                onChange={(e) => updateField('dni', e.target.value.replace(/\D/g, '').slice(0, 8))}
                onBlur={() => setTouched((t) => ({ ...t, dni: true }))}
                placeholder="74125896"
                className={`tw-input font-mono ${
                  touched.dni && !dniOk ? 'border-red-500' : dniOk ? 'border-emerald-500' : ''
                }`}
              />
              <div className="flex items-center justify-between mt-1 text-xs">
                <span className={touched.dni && !dniOk ? 'text-red-600' : 'text-slate-500'}>
                  Exactamente 8 dígitos
                </span>
                <span className="font-mono text-slate-400">{form.dni.length}/8</span>
              </div>
            </div>

            <div>
              <label htmlFor="reg-phone" className="tw-label">
                Celular (9 dígitos)
              </label>
              <input
                id="reg-phone"
                type="text"
                inputMode="numeric"
                maxLength={9}
                required
                value={form.phone}
                onChange={(e) => updateField('phone', e.target.value.replace(/\D/g, '').slice(0, 9))}
                onBlur={() => setTouched((t) => ({ ...t, phone: true }))}
                placeholder="987654321"
                className={`tw-input font-mono ${
                  touched.phone && !phoneOk ? 'border-red-500' : phoneOk ? 'border-emerald-500' : ''
                }`}
              />
              <div className="flex items-center justify-between mt-1 text-xs">
                <span className={touched.phone && !phoneOk ? 'text-red-600' : 'text-slate-500'}>
                  Exactamente 9 dígitos
                </span>
                <span className="font-mono text-slate-400">{form.phone.length}/9</span>
              </div>
            </div>
          </div>

          <div>
            <label htmlFor="reg-email" className="tw-label">
              Correo electrónico
            </label>
            <input
              id="reg-email"
              type="email"
              required
              autoComplete="email"
              value={form.email}
              onChange={(e) => updateField('email', e.target.value)}
              placeholder="tu@correo.pe"
              className="tw-input"
            />
          </div>

          <div>
            <label htmlFor="reg-password" className="tw-label">
              Contraseña
            </label>
            <input
              id="reg-password"
              type="password"
              required
              autoComplete="new-password"
              value={form.password}
              onChange={(e) => updateField('password', e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, password: true }))}
              placeholder="Mínimo 8 caracteres, letras y números"
              className="tw-input"
            />
            <div className="mt-1.5 flex items-center gap-1.5 text-xs">
              {passOk ? (
                <>
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                  <span className="text-emerald-700 font-medium">Contraseña segura</span>
                </>
              ) : (
                <>
                  <XCircle className="w-3.5 h-3.5 text-slate-400" />
                  <span className={touched.password ? 'text-red-600' : 'text-slate-500'}>
                    Mínimo 8 caracteres con al menos 1 letra y 1 número
                  </span>
                </>
              )}
            </div>
          </div>

          <button type="submit" disabled={submitting} className="w-full tw-btn-primary mt-2">
            <UserPlus className="w-4 h-4" />
            <span>{submitting ? 'Registrando...' : 'Crear mi cuenta'}</span>
          </button>

          <p className="text-center text-sm text-slate-600 pt-2 border-t border-stone-100">
            ¿Ya tienes una cuenta?{' '}
            <Link to="/login" className="font-bold text-coral-600 hover:text-coral-700">
              Inicia sesión
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
