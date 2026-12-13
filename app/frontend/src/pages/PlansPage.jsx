import { useCallback, useEffect, useState } from 'react';
import {
  Calendar,
  ClipboardList,
  Edit2,
  Info,
  Plus,
  Power,
  Utensils,
} from 'lucide-react';
import { api } from '../api/client';
import {
  DURATION_LABELS,
  SERVICE_DAYS_LABELS,
  formatCurrency,
  getPlanTotalServiceDays,
} from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

const EMPTY_PLAN = {
  name: '',
  description: '',
  price: '',
  duration_type: 'mensual',
  service_days: 'lunes_a_viernes',
  included_meals: 'Solo almuerzo',
};

export default function PlansPage() {
  const toast = useToast();
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showInactive, setShowInactive] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_PLAN);
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  const loadPlans = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get('/api/v1/plans', { active_only: !showInactive });
      setPlans(Array.isArray(data) ? data : []);
    } catch (err) {
      toast.error(err.message || 'No se pudieron cargar los planes.');
    } finally {
      setLoading(false);
    }
  }, [showInactive, toast]);

  useEffect(() => {
    loadPlans();
  }, [loadPlans]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_PLAN);
    setFormError('');
    setModalOpen(true);
  };

  const openEdit = (plan) => {
    setEditing(plan);
    setForm({
      name: plan.name || '',
      description: plan.description || '',
      price: String(plan.price ?? ''),
      duration_type: plan.duration_type || 'mensual',
      service_days: plan.service_days || 'lunes_a_viernes',
      included_meals: plan.included_meals || '',
    });
    setFormError('');
    setModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');
    const numPrice = Number(form.price);
    if (!numPrice || numPrice <= 0) {
      setFormError('El precio debe ser mayor a S/ 0.00.');
      return;
    }

    setSaving(true);
    try {
      const payload = {
        name: form.name.trim(),
        description: form.description.trim(),
        price: Math.round(numPrice * 100) / 100,
        duration_type: form.duration_type,
        service_days: form.service_days,
        included_meals: form.included_meals.trim(),
      };
      if (editing) {
        await api.put(`/api/v1/plans/${editing.id}`, payload);
        toast.success('Plan actualizado (las suscripciones existentes mantienen su precio pactado).');
      } else {
        await api.post('/api/v1/plans', payload);
        toast.success('Plan creado correctamente.');
      }
      setModalOpen(false);
      await loadPlans();
    } catch (err) {
      setFormError(err.message || 'No se pudo guardar el plan.');
    } finally {
      setSaving(false);
    }
  };

  const toggleStatus = async (plan) => {
    const next = !plan.is_active;
    try {
      await api.patch(`/api/v1/plans/${plan.id}/status`, { is_active: next });
      toast.success(`Plan ${next ? 'activado' : 'desactivado'}.`);
      await loadPlans();
    } catch (err) {
      toast.error(err.message || 'No se pudo cambiar el estado del plan.');
    }
  };

  const previewDays = getPlanTotalServiceDays(form.duration_type, form.service_days);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Planes de Pensión
          </h1>
          <p className="text-sm text-slate-500">
            Configura tarifas, duración, días de servicio y comidas incluidas
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600">
            <input
              type="checkbox"
              checked={showInactive}
              onChange={(e) => setShowInactive(e.target.checked)}
              className="rounded text-brand-600 focus:ring-brand-500"
            />
            Mostrar inactivos
          </label>
          <button type="button" onClick={openCreate} className="btn-primary">
            <Plus className="h-4 w-4" />
            Nuevo plan
          </button>
        </div>
      </div>

      {/* Info banner RF-14 */}
      <div className="flex items-start gap-2.5 rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" />
        <p>
          <strong>Protección de tarifas (RF-14):</strong> Editar el precio de un plan solo aplica a
          nuevas suscripciones o renovaciones futuras. Las suscripciones ya creadas conservan su
          precio pactado.
        </p>
      </div>

      {loading ? (
        <div className="card p-8 text-center text-sm text-slate-500">Cargando planes...</div>
      ) : plans.length === 0 ? (
        <div className="card p-10 text-center">
          <ClipboardList className="mx-auto mb-3 h-10 w-10 text-slate-300" />
          <p className="font-bold text-slate-800">Aún no hay planes registrados</p>
          <button type="button" onClick={openCreate} className="btn-primary mt-4">
            <Plus className="h-4 w-4" />
            Crear primer plan
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {plans.map((p) => {
            const totalDays =
              p.total_service_days || getPlanTotalServiceDays(p.duration_type, p.service_days);
            const dailyRate = totalDays > 0 ? Number(p.price) / totalDays : 0;
            return (
              <div
                key={p.id}
                className={`card flex flex-col justify-between p-5 transition ${
                  !p.is_active ? 'opacity-65' : ''
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-base font-extrabold text-slate-900">{p.name}</h3>
                    <StatusBadge
                      status={p.is_active ? 'activo' : 'inactivo'}
                      label={p.is_active ? 'Activo' : 'Inactivo'}
                      size="xs"
                    />
                  </div>
                  {p.description && (
                    <p className="mt-1 text-xs text-slate-500">{p.description}</p>
                  )}

                  <div className="mt-4 flex items-baseline gap-2">
                    <span className="text-3xl font-extrabold tracking-tight text-brand-600">
                      {formatCurrency(p.price)}
                    </span>
                    <span className="text-xs font-semibold text-slate-500">
                      / {DURATION_LABELS[p.duration_type] || p.duration_type}
                    </span>
                  </div>
                  <p className="text-[11px] font-medium text-slate-500">
                    Equivale a {formatCurrency(dailyRate)} por día ({totalDays} días de servicio)
                  </p>

                  <div className="mt-4 space-y-2 border-t border-slate-100 pt-3 text-xs text-slate-700">
                    <div className="flex items-center gap-2">
                      <Calendar className="h-4 w-4 text-slate-400" />
                      <span>
                        <strong>Días:</strong> {SERVICE_DAYS_LABELS[p.service_days] || p.service_days}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Utensils className="h-4 w-4 text-slate-400" />
                      <span>
                        <strong>Incluye:</strong> {p.included_meals}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="mt-5 flex items-center gap-2 border-t border-slate-100 pt-3">
                  <button
                    type="button"
                    onClick={() => openEdit(p)}
                    className="btn-secondary flex-1 py-2 text-xs"
                  >
                    <Edit2 className="h-3.5 w-3.5" />
                    Editar
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleStatus(p)}
                    className={`inline-flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                      p.is_active
                        ? 'border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100'
                        : 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                    }`}
                  >
                    <Power className="h-3.5 w-3.5" />
                    {p.is_active ? 'Desactivar' : 'Activar'}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Modal Plan */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? 'Editar plan' : 'Crear nuevo plan'}
        subtitle={`Duración calculada: ${previewDays} días efectivos de servicio`}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {formError}
            </div>
          )}

          <div>
            <label className="label-field">Nombre del plan *</label>
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
              placeholder="Ej. Almuerzo Mensual L-V"
              className="input-field"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="label-field">Precio (S/) *</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={form.price}
                onChange={(e) => setForm((f) => ({ ...f, price: e.target.value }))}
                placeholder="240.00"
                className="input-field"
              />
            </div>

            <div>
              <label className="label-field">Duración *</label>
              <select
                value={form.duration_type}
                onChange={(e) => setForm((f) => ({ ...f, duration_type: e.target.value }))}
                className="input-field"
              >
                <option value="semanal">Semanal (1 semana)</option>
                <option value="quincenal">Quincenal (2 semanas)</option>
                <option value="mensual">Mensual (4 semanas)</option>
              </select>
            </div>
          </div>

          <div>
            <label className="label-field">Días de servicio *</label>
            <select
              value={form.service_days}
              onChange={(e) => setForm((f) => ({ ...f, service_days: e.target.value }))}
              className="input-field"
            >
              <option value="lunes_a_viernes">Lunes a Viernes (5 días/semana)</option>
              <option value="lunes_a_sabado">Lunes a Sábado (6 días/semana)</option>
            </select>
          </div>

          <div>
            <label className="label-field">Comidas incluidas *</label>
            <input
              type="text"
              required
              value={form.included_meals}
              onChange={(e) => setForm((f) => ({ ...f, included_meals: e.target.value }))}
              placeholder="Ej. Solo almuerzo / Desayuno y almuerzo / Almuerzo y cena"
              className="input-field"
            />
          </div>

          <div>
            <label className="label-field">Descripción (opcional)</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
              placeholder="Detalles del plan..."
              className="input-field"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Guardando...' : editing ? 'Guardar cambios' : 'Crear plan'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
