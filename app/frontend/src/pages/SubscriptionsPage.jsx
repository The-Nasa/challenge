import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowLeftRight,
  Ban,
  CalendarClock,
  Info,
  PauseCircle,
  Plus,
  RefreshCw,
  RotateCw,
  Search,
} from 'lucide-react';
import { api } from '../api/client';
import {
  DURATION_LABELS,
  SERVICE_DAYS_LABELS,
  calculateProrationPreview,
  countServiceDaysISO,
  formatCurrency,
  formatDate,
  todayLimaISO,
} from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

const STATUS_FILTERS = [
  { key: '', label: 'Todas' },
  { key: 'pendiente_pago', label: 'Pendiente pago' },
  { key: 'activa', label: 'Activa' },
  { key: 'por_vencer', label: 'Por vencer' },
  { key: 'vencida', label: 'Vencida' },
  { key: 'suspendida', label: 'Suspendida' },
  { key: 'cancelada', label: 'Cancelada' },
];

export default function SubscriptionsPage() {
  const toast = useToast();
  const [subscriptions, setSubscriptions] = useState([]);
  const [clients, setClients] = useState([]);
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');

  // Assign modal
  const [assignOpen, setAssignOpen] = useState(false);
  const [assignForm, setAssignForm] = useState({
    client_id: '',
    plan_id: '',
    start_date: todayLimaISO(),
    apply_credit: true,
    notes: '',
  });
  const [assignError, setAssignError] = useState('');
  const [saving, setSaving] = useState(false);

  // Suspend modal
  const [suspendSub, setSuspendSub] = useState(null);
  const [suspendForm, setSuspendForm] = useState({
    start_date: todayLimaISO(),
    end_date: todayLimaISO(),
    reason: '',
  });
  const [suspendError, setSuspendError] = useState('');

  // Change plan modal
  const [changeSub, setChangeSub] = useState(null);
  const [newPlanId, setNewPlanId] = useState('');
  const [changeError, setChangeError] = useState('');

  // Cancel modal
  const [cancelSub, setCancelSub] = useState(null);
  const [cancelReason, setCancelReason] = useState('');

  // Detail / suspensions modal
  const [detailSub, setDetailSub] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [subsData, clientsData, plansData] = await Promise.all([
        api.get('/api/v1/subscriptions', { status: statusFilter || undefined }),
        api.get('/api/v1/clients'),
        api.get('/api/v1/plans', { active_only: true }),
      ]);
      setSubscriptions(Array.isArray(subsData) ? subsData : []);
      setClients(Array.isArray(clientsData) ? clientsData.filter((c) => c.is_active) : []);
      setPlans(Array.isArray(plansData) ? plansData : []);
    } catch (err) {
      toast.error(err.message || 'No se pudieron cargar las suscripciones.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, toast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const filteredSubs = subscriptions.filter((s) => {
    if (!search.trim()) return true;
    const q = search.trim().toLowerCase();
    return (
      String(s.client_name || '').toLowerCase().includes(q) ||
      String(s.client_dni || '').includes(q) ||
      String(s.plan_name_snapshot || s.plan_name || '')
        .toLowerCase()
        .includes(q)
    );
  });

  const selectedClientForAssign = clients.find((c) => String(c.id) === String(assignForm.client_id));

  const submitAssign = async (e) => {
    e.preventDefault();
    setAssignError('');
    if (!assignForm.client_id || !assignForm.plan_id) {
      setAssignError('Selecciona un cliente y un plan.');
      return;
    }
    setSaving(true);
    try {
      const res = await api.post('/api/v1/subscriptions', {
        client_id: Number(assignForm.client_id),
        plan_id: Number(assignForm.plan_id),
        start_date: assignForm.start_date,
        apply_credit: assignForm.apply_credit,
        notes: assignForm.notes.trim(),
      });
      const creditMsg =
        Number(res?.credit_applied || 0) > 0
          ? ` Se aplicó ${formatCurrency(res.credit_applied)} de saldo a favor.`
          : '';
      toast.success(`Suscripción asignada correctamente.${creditMsg}`);
      setAssignOpen(false);
      await loadAll();
    } catch (err) {
      setAssignError(err.message || 'No se pudo asignar la suscripción.');
    } finally {
      setSaving(false);
    }
  };

  const handleRenew = async (sub) => {
    if (
      !window.confirm(
        `¿Renovar en 1 clic la suscripción de ${sub.client_name} con el plan "${sub.plan_name_snapshot || sub.plan_name}"?`
      )
    ) {
      return;
    }
    try {
      const res = await api.post(`/api/v1/subscriptions/${sub.id}/renew`, { apply_credit: true });
      const creditMsg =
        Number(res?.credit_applied || 0) > 0
          ? ` Saldo a favor aplicado: ${formatCurrency(res.credit_applied)}.`
          : '';
      toast.success(
        `Suscripción renovada. Saldo pendiente: ${formatCurrency(res?.pending_balance)}.${creditMsg}`
      );
      await loadAll();
    } catch (err) {
      toast.error(err.message || 'No se pudo renovar la suscripción.');
    }
  };

  const openSuspend = (sub) => {
    const start = sub.start_date > todayLimaISO() ? sub.start_date : todayLimaISO();
    setSuspendSub(sub);
    setSuspendForm({ start_date: start, end_date: start, reason: '' });
    setSuspendError('');
  };

  const suspendPreviewDays = suspendSub
    ? countServiceDaysISO(
        suspendForm.start_date,
        suspendForm.end_date <= suspendSub.end_date ? suspendForm.end_date : suspendSub.end_date,
        suspendSub.service_days_snapshot || 'lunes_a_viernes'
      )
    : 0;

  const submitSuspend = async (e) => {
    e.preventDefault();
    setSuspendError('');
    setSaving(true);
    try {
      const res = await api.post(`/api/v1/subscriptions/${suspendSub.id}/suspend`, {
        start_date: suspendForm.start_date,
        end_date: suspendForm.end_date,
        reason: suspendForm.reason.trim(),
      });
      const susp = res?.suspension;
      toast.success(
        `Suspensión registrada (${susp?.suspended_service_days ?? suspendPreviewDays} día(s) repuestos). Nuevo vencimiento: ${formatDate(susp?.new_end_date)}.`
      );
      setSuspendSub(null);
      await loadAll();
    } catch (err) {
      setSuspendError(err.message || 'No se pudo suspender la suscripción.');
    } finally {
      setSaving(false);
    }
  };

  const openChangePlan = (sub) => {
    setChangeSub(sub);
    const other = plans.find((p) => p.id !== sub.plan_id);
    setNewPlanId(other ? String(other.id) : '');
    setChangeError('');
  };

  const selectedNewPlan = plans.find((p) => String(p.id) === String(newPlanId));
  const prorationPreview =
    changeSub && selectedNewPlan ? calculateProrationPreview(changeSub, selectedNewPlan) : null;

  const submitChangePlan = async (e) => {
    e.preventDefault();
    setChangeError('');
    if (!newPlanId) {
      setChangeError('Selecciona el nuevo plan.');
      return;
    }
    setSaving(true);
    try {
      const res = await api.post(`/api/v1/subscriptions/${changeSub.id}/change-plan`, {
        new_plan_id: Number(newPlanId),
      });
      let msg = `Plan cambiado correctamente (${res.remaining_days} días restantes).`;
      if (Number(res.amount_to_pay) > 0) {
        msg += ` Diferencia por pagar: ${formatCurrency(res.amount_to_pay)}.`;
      } else if (Number(res.credit_generated) > 0) {
        msg += ` Saldo a favor generado: ${formatCurrency(res.credit_generated)}.`;
      }
      toast.success(msg);
      setChangeSub(null);
      await loadAll();
    } catch (err) {
      setChangeError(err.message || 'No se pudo cambiar el plan.');
    } finally {
      setSaving(false);
    }
  };

  const submitCancel = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post(`/api/v1/subscriptions/${cancelSub.id}/cancel`, {
        reason: cancelReason.trim() || 'Cancelación manual por administrador',
      });
      toast.success('Suscripción cancelada.');
      setCancelSub(null);
      setCancelReason('');
      await loadAll();
    } catch (err) {
      toast.error(err.message || 'No se pudo cancelar la suscripción.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Suscripciones
          </h1>
          <p className="text-sm text-slate-500">
            Asignación de planes, renovaciones en 1 clic, suspensiones y cambio de plan prorrateado
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" onClick={loadAll} className="btn-secondary py-2">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            type="button"
            onClick={() => {
              setAssignForm({
                client_id: clients[0]?.id ? String(clients[0].id) : '',
                plan_id: plans[0]?.id ? String(plans[0].id) : '',
                start_date: todayLimaISO(),
                apply_credit: true,
                notes: '',
              });
              setAssignError('');
              setAssignOpen(true);
            }}
            className="btn-primary"
          >
            <Plus className="h-4 w-4" />
            Asignar plan
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="card space-y-3 p-4">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filtrar por cliente, DNI o nombre de plan..."
            className="input-field pl-10"
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {STATUS_FILTERS.map((f) => (
            <button
              key={f.key}
              type="button"
              onClick={() => setStatusFilter(f.key)}
              className={`rounded-full px-3 py-1.5 text-xs font-bold transition ${
                statusFilter === f.key
                  ? 'bg-brand-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* List */}
      {loading ? (
        <div className="card p-8 text-center text-sm text-slate-500">Cargando suscripciones...</div>
      ) : filteredSubs.length === 0 ? (
        <div className="card p-10 text-center">
          <CalendarClock className="mx-auto mb-3 h-10 w-10 text-slate-300" />
          <p className="font-bold text-slate-800">No hay suscripciones para mostrar</p>
        </div>
      ) : (
        <div className="space-y-3">
          {filteredSubs.map((s) => {
            const canRenew = ['vencida', 'por_vencer', 'cancelada'].includes(s.status);
            const canSuspendOrChange = ['activa', 'por_vencer'].includes(s.status);
            const canCancel = !['vencida', 'cancelada'].includes(s.status);

            return (
              <div key={s.id} className="card p-4">
                <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/clientes/${s.client_id}`}
                        className="text-base font-extrabold text-slate-900 hover:text-brand-600"
                      >
                        {s.client_name}
                      </Link>
                      {s.client_dni && (
                        <span className="text-xs text-slate-400">DNI {s.client_dni}</span>
                      )}
                      <StatusBadge status={s.status} size="xs" />
                    </div>
                    <p className="text-sm font-semibold text-slate-700">
                      {s.plan_name_snapshot || s.plan_name} •{' '}
                      <span className="text-slate-500">
                        {SERVICE_DAYS_LABELS[s.service_days_snapshot] || s.service_days_snapshot} (
                        {s.total_service_days} días)
                      </span>
                    </p>
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
                      <span>
                        Periodo: <strong>{formatDate(s.start_date)}</strong> al{' '}
                        <strong>{formatDate(s.end_date)}</strong>
                      </span>
                      {typeof s.days_remaining === 'number' && !['vencida', 'cancelada'].includes(s.status) && (
                        <span className="font-semibold text-brand-700">
                          {s.days_remaining} día(s) restantes
                        </span>
                      )}
                      {s.suspensions?.length > 0 && (
                        <button
                          type="button"
                          onClick={() => setDetailSub(s)}
                          className="inline-flex items-center gap-1 font-semibold text-indigo-600 hover:underline"
                        >
                          <Info className="h-3.5 w-3.5" />
                          {s.suspensions.length} suspensión(es)
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Financials + Actions */}
                  <div className="flex flex-col gap-3 border-t border-slate-100 pt-3 lg:items-end lg:border-t-0 lg:pt-0">
                    <div className="flex flex-wrap items-center gap-4 text-xs">
                      <div>
                        <span className="text-slate-500">Pactado: </span>
                        <strong className="text-slate-900">{formatCurrency(s.agreed_price)}</strong>
                      </div>
                      <div>
                        <span className="text-slate-500">Pagado: </span>
                        <strong className="text-emerald-700">{formatCurrency(s.total_paid)}</strong>
                      </div>
                      <div>
                        <span className="text-slate-500">Saldo: </span>
                        <strong
                          className={
                            Number(s.pending_balance) > 0 ? 'text-rose-600' : 'text-slate-600'
                          }
                        >
                          {formatCurrency(s.pending_balance)}
                        </strong>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      {canRenew && (
                        <button
                          type="button"
                          onClick={() => handleRenew(s)}
                          className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                        >
                          <RotateCw className="h-3.5 w-3.5" />
                          Renovar (1 clic)
                        </button>
                      )}
                      {canSuspendOrChange && (
                        <>
                          <button
                            type="button"
                            onClick={() => openSuspend(s)}
                            className="inline-flex items-center gap-1 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
                          >
                            <PauseCircle className="h-3.5 w-3.5" />
                            Suspender
                          </button>
                          <button
                            type="button"
                            onClick={() => openChangePlan(s)}
                            className="inline-flex items-center gap-1 rounded-xl border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-bold text-brand-700 hover:bg-brand-100"
                          >
                            <ArrowLeftRight className="h-3.5 w-3.5" />
                            Cambiar plan
                          </button>
                        </>
                      )}
                      {canCancel && (
                        <button
                          type="button"
                          onClick={() => {
                            setCancelSub(s);
                            setCancelReason('');
                          }}
                          className="inline-flex items-center gap-1 rounded-xl border border-rose-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50"
                        >
                          <Ban className="h-3.5 w-3.5" />
                          Cancelar
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Modal: Asignar plan (RF-16, RF-21) */}
      <Modal
        open={assignOpen}
        onClose={() => setAssignOpen(false)}
        title="Asignar plan a cliente"
        subtitle="La fecha de vencimiento se calcula automáticamente según los días de servicio"
      >
        <form onSubmit={submitAssign} className="space-y-4">
          {assignError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {assignError}
            </div>
          )}

          <div>
            <label className="label-field">Cliente activo *</label>
            <select
              required
              value={assignForm.client_id}
              onChange={(e) => setAssignForm((f) => ({ ...f, client_id: e.target.value }))}
              className="input-field"
            >
              <option value="">Selecciona un cliente...</option>
              {clients.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} — DNI {c.dni}
                  {Number(c.credit_balance) > 0
                    ? ` (Saldo a favor: ${formatCurrency(c.credit_balance)})`
                    : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="label-field">Plan activo *</label>
            <select
              required
              value={assignForm.plan_id}
              onChange={(e) => setAssignForm((f) => ({ ...f, plan_id: e.target.value }))}
              className="input-field"
            >
              <option value="">Selecciona un plan...</option>
              {plans.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} — {formatCurrency(p.price)} ({DURATION_LABELS[p.duration_type]},{' '}
                  {SERVICE_DAYS_LABELS[p.service_days]})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="label-field">Fecha de inicio *</label>
            <input
              type="date"
              required
              value={assignForm.start_date}
              onChange={(e) => setAssignForm((f) => ({ ...f, start_date: e.target.value }))}
              className="input-field"
            />
          </div>

          {Number(selectedClientForAssign?.credit_balance || 0) > 0 && (
            <label className="flex cursor-pointer items-center gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
              <input
                type="checkbox"
                checked={assignForm.apply_credit}
                onChange={(e) => setAssignForm((f) => ({ ...f, apply_credit: e.target.checked }))}
                className="rounded text-emerald-600 focus:ring-emerald-500"
              />
              Aplicar automáticamente saldo a favor disponible (
              {formatCurrency(selectedClientForAssign.credit_balance)})
            </label>
          )}

          <div>
            <label className="label-field">Notas (opcional)</label>
            <input
              type="text"
              value={assignForm.notes}
              onChange={(e) => setAssignForm((f) => ({ ...f, notes: e.target.value }))}
              placeholder="Ej. Inicio de pensión mensual"
              className="input-field"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAssignOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Asignando...' : 'Asignar plan'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Suspender temporalmente (RF-18) */}
      <Modal
        open={Boolean(suspendSub)}
        onClose={() => setSuspendSub(null)}
        title="Suspender suscripción temporalmente"
        subtitle={
          suspendSub
            ? `${suspendSub.client_name} • Vigente hasta ${formatDate(suspendSub.end_date)}`
            : ''
        }
      >
        <form onSubmit={submitSuspend} className="space-y-4">
          {suspendError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {suspendError}
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="label-field">Fecha inicio suspensión *</label>
              <input
                type="date"
                required
                value={suspendForm.start_date}
                onChange={(e) => setSuspendForm((f) => ({ ...f, start_date: e.target.value }))}
                className="input-field"
              />
            </div>
            <div>
              <label className="label-field">Fecha fin suspensión *</label>
              <input
                type="date"
                required
                value={suspendForm.end_date}
                onChange={(e) => setSuspendForm((f) => ({ ...f, end_date: e.target.value }))}
                className="input-field"
              />
            </div>
          </div>

          <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-3 text-xs text-indigo-900">
            <strong>Reposición automática (RF-18):</strong> Se suspenderán aproximadamente{' '}
            <strong>{suspendPreviewDays} día(s) de servicio</strong>, que se repondrán
            automáticamente extendiendo la fecha de vencimiento.
          </div>

          <div>
            <label className="label-field">Motivo *</label>
            <input
              type="text"
              required
              value={suspendForm.reason}
              onChange={(e) => setSuspendForm((f) => ({ ...f, reason: e.target.value }))}
              placeholder="Ej. Viaje familiar / Descanso médico"
              className="input-field"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setSuspendSub(null)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Procesando...' : 'Confirmar suspensión'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Cambiar plan con prorrateo (RF-20) */}
      <Modal
        open={Boolean(changeSub)}
        onClose={() => setChangeSub(null)}
        title="Cambiar de plan (Prorrateo automático)"
        subtitle={
          changeSub
            ? `${changeSub.client_name} • Actual: ${changeSub.plan_name_snapshot || changeSub.plan_name}`
            : ''
        }
      >
        <form onSubmit={submitChangePlan} className="space-y-4">
          {changeError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {changeError}
            </div>
          )}

          <div>
            <label className="label-field">Nuevo plan *</label>
            <select
              required
              value={newPlanId}
              onChange={(e) => setNewPlanId(e.target.value)}
              className="input-field"
            >
              <option value="">Selecciona un nuevo plan...</option>
              {plans
                .filter((p) => p.id !== changeSub?.plan_id)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} — {formatCurrency(p.price)} ({DURATION_LABELS[p.duration_type]},{' '}
                    {SERVICE_DAYS_LABELS[p.service_days]})
                  </option>
                ))}
            </select>
          </div>

          {prorationPreview && (
            <div className="rounded-xl border border-brand-200 bg-brand-50/60 p-4 text-xs">
              <p className="mb-2 font-bold uppercase tracking-wide text-brand-800">
                Vista previa del prorrateo
              </p>
              {prorationPreview.error ? (
                <p className="text-rose-700">{prorationPreview.error}</p>
              ) : (
                <div className="space-y-1.5 text-slate-700">
                  <div className="flex justify-between">
                    <span>Días de servicio restantes:</span>
                    <strong>{prorationPreview.remainingDays} días</strong>
                  </div>
                  <div className="flex justify-between">
                    <span>Valor no utilizado del plan actual:</span>
                    <strong>{formatCurrency(prorationPreview.unusedValue)}</strong>
                  </div>
                  <div className="flex justify-between">
                    <span>Costo prorrateado del nuevo plan:</span>
                    <strong>{formatCurrency(prorationPreview.newProratedCost)}</strong>
                  </div>
                  <div className="flex justify-between border-t border-brand-200 pt-1.5 text-sm font-extrabold">
                    <span>
                      {prorationPreview.difference >= 0
                        ? 'Diferencia a pagar:'
                        : 'Saldo a favor generado:'}
                    </span>
                    <span
                      className={
                        prorationPreview.difference > 0 ? 'text-rose-700' : 'text-emerald-700'
                      }
                    >
                      {formatCurrency(Math.abs(prorationPreview.difference))}
                    </span>
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setChangeSub(null)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving || !newPlanId} className="btn-primary">
              {saving ? 'Aplicando...' : 'Confirmar cambio de plan'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Cancelar suscripción */}
      <Modal
        open={Boolean(cancelSub)}
        onClose={() => setCancelSub(null)}
        title="Cancelar suscripción"
        subtitle={cancelSub ? `${cancelSub.client_name} • ${cancelSub.plan_name_snapshot}` : ''}
      >
        <form onSubmit={submitCancel} className="space-y-4">
          <div>
            <label className="label-field">Motivo de cancelación</label>
            <input
              type="text"
              required
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              placeholder="Ej. Cancelación solicitada por el cliente"
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCancelSub(null)} className="btn-secondary">
              Volver
            </button>
            <button type="submit" disabled={saving} className="btn-danger">
              {saving ? 'Cancelando...' : 'Confirmar cancelación'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Historial de suspensiones */}
      <Modal
        open={Boolean(detailSub)}
        onClose={() => setDetailSub(null)}
        title="Historial de suspensiones"
        subtitle={detailSub ? `${detailSub.client_name} • ${detailSub.plan_name_snapshot}` : ''}
      >
        <div className="space-y-3">
          {(detailSub?.suspensions || []).map((sp) => (
            <div key={sp.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
              <p className="font-bold text-slate-900">
                {formatDate(sp.start_date)} al {formatDate(sp.end_date)} ({sp.suspended_service_days}{' '}
                día(s) repuestos)
              </p>
              <p className="mt-1 text-slate-600">Motivo: {sp.reason}</p>
              <p className="mt-1 text-indigo-700 font-semibold">
                Vencimiento extendido: {formatDate(sp.previous_end_date)} →{' '}
                {formatDate(sp.new_end_date)}
              </p>
            </div>
          ))}
        </div>
      </Modal>
    </div>
  );
}
