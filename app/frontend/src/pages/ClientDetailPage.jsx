import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowLeftRight,
  Ban,
  CalendarClock,
  CreditCard,
  FileDown,
  Image as ImageIcon,
  Mail,
  MapPin,
  MessageCircle,
  PauseCircle,
  Phone,
  Plus,
  RotateCw,
  Truck,
  Wallet,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import {
  DURATION_LABELS,
  PAYMENT_METHOD_LABELS,
  SERVICE_DAYS_LABELS,
  buildWhatsappDirectUrl,
  calculateProrationPreview,
  formatCurrency,
  formatDate,
  formatTime,
  todayLimaISO,
} from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

export default function ClientDetailPage() {
  const { id } = useParams();
  const { isAdmin } = useAuth();
  const toast = useToast();

  const [client, setClient] = useState(null);
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('subscriptions'); // subscriptions | payments | deliveries

  // Modals
  const [assignOpen, setAssignOpen] = useState(false);
  const [assignForm, setAssignForm] = useState({
    plan_id: '',
    start_date: todayLimaISO(),
    apply_credit: true,
    notes: '',
  });

  const [payOpen, setPayOpen] = useState(false);
  const [payForm, setPayForm] = useState({
    amount: '',
    payment_date: todayLimaISO(),
    method: 'yape',
    operation_number: '',
    notes: '',
  });
  const [voucherFile, setVoucherFile] = useState(null);

  const [suspendOpen, setSuspendOpen] = useState(false);
  const [suspendForm, setSuspendForm] = useState({
    start_date: todayLimaISO(),
    end_date: todayLimaISO(),
    reason: '',
  });

  const [changeOpen, setChangeOpen] = useState(false);
  const [newPlanId, setNewPlanId] = useState('');

  const [voidTarget, setVoidTarget] = useState(null);
  const [voidReason, setVoidReason] = useState('');

  const [voucherUrl, setVoucherUrl] = useState('');
  const [saving, setSaving] = useState(false);

  const loadClient = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get(`/api/v1/clients/${id}`);
      setClient(data);
      if (isAdmin) {
        const p = await api.get('/api/v1/plans', { active_only: true });
        setPlans(Array.isArray(p) ? p : []);
      }
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar la ficha del cliente.');
    } finally {
      setLoading(false);
    }
  }, [id, isAdmin, toast]);

  useEffect(() => {
    loadClient();
  }, [loadClient]);

  if (loading) {
    return <div className="card p-10 text-center text-sm text-slate-500">Cargando ficha...</div>;
  }

  if (!client) {
    return (
      <div className="card p-10 text-center">
        <p className="font-bold text-slate-800">Cliente no encontrado</p>
        <Link to="/clientes" className="btn-secondary mt-4">
          Volver a clientes
        </Link>
      </div>
    );
  }

  const sub = client.current_subscription;
  const hasLiveSub =
    sub && ['pendiente_pago', 'activa', 'por_vencer', 'suspendida'].includes(sub.status);
  const canRenew = sub && ['vencida', 'por_vencer', 'cancelada'].includes(sub.status);
  const canSuspendOrChange = sub && ['activa', 'por_vencer'].includes(sub.status);
  const directWa = buildWhatsappDirectUrl(client.phone);

  const submitAssign = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/api/v1/subscriptions', {
        client_id: client.id,
        plan_id: Number(assignForm.plan_id),
        start_date: assignForm.start_date,
        apply_credit: assignForm.apply_credit,
        notes: assignForm.notes.trim(),
      });
      toast.success('Plan asignado correctamente.');
      setAssignOpen(false);
      await loadClient();
    } catch (err) {
      toast.error(err.message || 'No se pudo asignar el plan.');
    } finally {
      setSaving(false);
    }
  };

  const submitPayment = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.post('/api/v1/payments', {
        client_id: client.id,
        subscription_id: sub?.id || null,
        amount: Math.round(Number(payForm.amount) * 100) / 100,
        payment_date: payForm.payment_date,
        method: payForm.method,
        operation_number: payForm.operation_number.trim(),
        notes: payForm.notes.trim(),
      });
      if (voucherFile && res?.payment?.id) {
        const fd = new FormData();
        fd.append('file', voucherFile);
        await api.upload(`/api/v1/payments/${res.payment.id}/voucher`, fd).catch(() => {});
      }
      toast.success(`Pago ${res?.payment?.receipt_number || ''} registrado.`);
      setPayOpen(false);
      setVoucherFile(null);
      await loadClient();
    } catch (err) {
      toast.error(err.message || 'Error al registrar el pago.');
    } finally {
      setSaving(false);
    }
  };

  const handleRenew = async () => {
    if (!sub) return;
    if (!window.confirm('¿Renovar suscripción en 1 clic con el mismo plan?')) return;
    try {
      const res = await api.post(`/api/v1/subscriptions/${sub.id}/renew`, { apply_credit: true });
      toast.success(
        `Suscripción renovada. Saldo pendiente: ${formatCurrency(res?.pending_balance)}.`
      );
      await loadClient();
    } catch (err) {
      toast.error(err.message || 'No se pudo renovar.');
    }
  };

  const submitSuspend = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.post(`/api/v1/subscriptions/${sub.id}/suspend`, {
        start_date: suspendForm.start_date,
        end_date: suspendForm.end_date,
        reason: suspendForm.reason.trim(),
      });
      toast.success(
        `Suspensión aplicada. Nuevo fin: ${formatDate(res?.suspension?.new_end_date)}.`
      );
      setSuspendOpen(false);
      await loadClient();
    } catch (err) {
      toast.error(err.message || 'No se pudo suspender.');
    } finally {
      setSaving(false);
    }
  };

  const submitChangePlan = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.post(`/api/v1/subscriptions/${sub.id}/change-plan`, {
        new_plan_id: Number(newPlanId),
      });
      toast.success(
        `Plan cambiado (${res.remaining_days} días restantes). Por pagar: ${formatCurrency(res.amount_to_pay)}.`
      );
      setChangeOpen(false);
      await loadClient();
    } catch (err) {
      toast.error(err.message || 'No se pudo cambiar de plan.');
    } finally {
      setSaving(false);
    }
  };

  const submitVoid = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post(`/api/v1/payments/${voidTarget.id}/void`, {
        void_reason: voidReason.trim(),
      });
      toast.success('Pago anulado correctamente.');
      setVoidTarget(null);
      setVoidReason('');
      await loadClient();
    } catch (err) {
      toast.error(err.message || 'No se pudo anular el pago.');
    } finally {
      setSaving(false);
    }
  };

  const openVoucher = async (paymentId) => {
    try {
      const url = await api.fetchBlobUrl(`/api/v1/payments/${paymentId}/voucher`);
      setVoucherUrl(url);
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar el comprobante.');
    }
  };

  const selectedNewPlan = plans.find((p) => String(p.id) === String(newPlanId));
  const prorationPreview =
    sub && selectedNewPlan ? calculateProrationPreview(sub, selectedNewPlan) : null;

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-2">
        <Link
          to="/clientes"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-brand-600"
        >
          <ArrowLeft className="h-4 w-4" />
          Volver a clientes
        </Link>
      </div>

      {/* Client Header Card */}
      <div className="card p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl font-extrabold text-slate-900 sm:text-2xl">
                {client.full_name}
              </h1>
              <StatusBadge
                status={client.derived_status || (client.is_active ? 'activo' : 'inactivo')}
              />
            </div>

            <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-slate-600 sm:text-sm">
              <span>
                <strong>DNI:</strong> {client.dni}
              </span>
              <a
                href={`tel:${client.phone}`}
                className="inline-flex items-center gap-1 font-semibold text-slate-700 hover:text-brand-600"
              >
                <Phone className="h-3.5 w-3.5" />
                {client.phone}
              </a>
              {client.email && (
                <span className="inline-flex items-center gap-1">
                  <Mail className="h-3.5 w-3.5 text-slate-400" />
                  {client.email}
                </span>
              )}
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-slate-400" />
                {client.zone || 'General'} (Orden #{client.route_order ?? 0})
              </span>
            </div>

            <p className="text-sm text-slate-700">
              <strong>Dirección:</strong> {client.address}
              {client.reference ? ` — Ref: ${client.reference}` : ''}
            </p>

            {client.notes && (
              <div className="inline-flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-bold text-amber-900">
                <AlertTriangle className="h-4 w-4 text-amber-600" />
                Observaciones / alergias: {client.notes}
              </div>
            )}
          </div>

          {/* WhatsApp Links */}
          <div className="flex flex-wrap items-center gap-2">
            {isAdmin && client.whatsapp_collection_url && (
              <a
                href={client.whatsapp_collection_url}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-whatsapp py-2 text-xs"
              >
                <MessageCircle className="h-4 w-4" />
                Cobrar por WhatsApp
              </a>
            )}
            {isAdmin && client.whatsapp_renewal_url && (
              <a
                href={client.whatsapp_renewal_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-100"
              >
                <MessageCircle className="h-4 w-4" />
                Recordar renovación
              </a>
            )}
            {directWa && (
              <a
                href={directWa}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-secondary py-2 text-xs"
              >
                <MessageCircle className="h-4 w-4 text-emerald-600" />
                Chat WhatsApp
              </a>
            )}
          </div>
        </div>

        {/* Financial & Plan Summary */}
        <div className="mt-5 grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-100 bg-slate-50 p-3.5">
            <p className="text-xs font-semibold text-slate-500">Plan actual</p>
            {sub ? (
              <div className="mt-1">
                <div className="flex items-center gap-2">
                  <p className="font-bold text-slate-900">
                    {sub.plan_name_snapshot || sub.plan_name}
                  </p>
                  <StatusBadge status={sub.status} size="xs" />
                </div>
                <p className="mt-0.5 text-xs text-slate-500">
                  {formatDate(sub.start_date)} al {formatDate(sub.end_date)}
                </p>
              </div>
            ) : (
              <p className="mt-1 text-sm font-semibold text-slate-400">Sin suscripción activa</p>
            )}
          </div>

          <div className="rounded-xl border border-rose-100 bg-rose-50/50 p-3.5">
            <p className="text-xs font-semibold text-rose-700">Deuda pendiente</p>
            <p className="mt-1 text-2xl font-extrabold text-rose-700">
              {formatCurrency(client.total_pending_debt)}
            </p>
          </div>

          <div className="rounded-xl border border-emerald-100 bg-emerald-50/50 p-3.5">
            <p className="flex items-center gap-1 text-xs font-semibold text-emerald-700">
              <Wallet className="h-3.5 w-3.5" />
              Saldo a favor
            </p>
            <p className="mt-1 text-2xl font-extrabold text-emerald-700">
              {formatCurrency(client.credit_balance)}
            </p>
          </div>
        </div>

        {/* Admin Action Bar */}
        {isAdmin && (
          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
            {!hasLiveSub && client.is_active && (
              <button
                type="button"
                onClick={() => {
                  setAssignForm({
                    plan_id: plans[0]?.id ? String(plans[0].id) : '',
                    start_date: todayLimaISO(),
                    apply_credit: true,
                    notes: '',
                  });
                  setAssignOpen(true);
                }}
                className="btn-primary py-2 text-xs"
              >
                <Plus className="h-4 w-4" />
                Asignar plan
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setPayForm({
                  amount:
                    Number(client.total_pending_debt || 0) > 0
                      ? String(client.total_pending_debt)
                      : '',
                  payment_date: todayLimaISO(),
                  method: 'yape',
                  operation_number: '',
                  notes: '',
                });
                setPayOpen(true);
              }}
              className="btn-primary py-2 text-xs"
            >
              <CreditCard className="h-4 w-4" />
              Registrar pago
            </button>
            {canRenew && (
              <button
                type="button"
                onClick={handleRenew}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-emerald-700"
              >
                <RotateCw className="h-4 w-4" />
                Renovar (1 clic)
              </button>
            )}
            {canSuspendOrChange && (
              <>
                <button
                  type="button"
                  onClick={() => {
                    const start = sub.start_date > todayLimaISO() ? sub.start_date : todayLimaISO();
                    setSuspendForm({ start_date: start, end_date: start, reason: '' });
                    setSuspendOpen(true);
                  }}
                  className="btn-secondary py-2 text-xs"
                >
                  <PauseCircle className="h-4 w-4 text-indigo-600" />
                  Suspender
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const other = plans.find((p) => p.id !== sub.plan_id);
                    setNewPlanId(other ? String(other.id) : '');
                    setChangeOpen(true);
                  }}
                  className="btn-secondary py-2 text-xs"
                >
                  <ArrowLeftRight className="h-4 w-4 text-brand-600" />
                  Cambiar plan
                </button>
              </>
            )}
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
        <button
          type="button"
          onClick={() => setTab('subscriptions')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold ${
            tab === 'subscriptions' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <CalendarClock className="h-4 w-4" />
          Suscripciones ({client.subscriptions?.length || 0})
        </button>
        <button
          type="button"
          onClick={() => setTab('payments')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold ${
            tab === 'payments' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <CreditCard className="h-4 w-4" />
          Pagos ({client.payments?.length || 0})
        </button>
        <button
          type="button"
          onClick={() => setTab('deliveries')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold ${
            tab === 'deliveries' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <Truck className="h-4 w-4" />
          Entregas ({client.deliveries?.length || 0})
        </button>
      </div>

      {/* Tab Content */}
      {tab === 'subscriptions' && (
        <div className="space-y-3">
          {(client.subscriptions || []).length === 0 ? (
            <div className="card p-8 text-center text-sm text-slate-500">
              Este cliente aún no tiene suscripciones registradas.
            </div>
          ) : (
            client.subscriptions.map((s) => (
              <div key={s.id} className="card p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-slate-900">
                        {s.plan_name_snapshot || s.plan_name}
                      </span>
                      <StatusBadge status={s.status} size="xs" />
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {formatDate(s.start_date)} al {formatDate(s.end_date)} •{' '}
                      {SERVICE_DAYS_LABELS[s.service_days_snapshot] || s.service_days_snapshot} (
                      {s.total_service_days} días)
                    </p>
                  </div>
                  <div className="text-right text-xs">
                    <p className="font-bold text-slate-900">
                      Pactado: {formatCurrency(s.agreed_price)}
                    </p>
                    <p
                      className={
                        Number(s.pending_balance) > 0
                          ? 'font-bold text-rose-600'
                          : 'text-emerald-700'
                      }
                    >
                      Saldo pendiente: {formatCurrency(s.pending_balance)}
                    </p>
                  </div>
                </div>
                {s.suspensions?.length > 0 && (
                  <div className="mt-3 space-y-1 border-t border-slate-100 pt-2">
                    {s.suspensions.map((sp) => (
                      <p key={sp.id} className="text-xs text-indigo-700">
                        Suspensión: {formatDate(sp.start_date)} – {formatDate(sp.end_date)} (
                        {sp.suspended_service_days} día(s) repuestos → fin {formatDate(sp.new_end_date)})
                        • {sp.reason}
                      </p>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {tab === 'payments' && (
        <div className="card overflow-hidden">
          {(client.payments || []).length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-500">
              No hay pagos registrados para este cliente.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Recibo / Fecha</th>
                    <th className="px-4 py-3">Método</th>
                    <th className="px-4 py-3 text-right">Monto</th>
                    <th className="px-4 py-3">Estado</th>
                    {isAdmin && <th className="px-4 py-3 text-right">Acciones</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {client.payments.map((p) => (
                    <tr key={p.id} className={p.is_voided ? 'bg-rose-50/30 opacity-75' : ''}>
                      <td className="whitespace-nowrap px-4 py-3">
                        <p className="font-mono text-xs font-bold">{p.receipt_number}</p>
                        <p className="text-xs text-slate-500">{formatDate(p.payment_date)}</p>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        {PAYMENT_METHOD_LABELS[p.method] || p.method}
                        {p.operation_number && (
                          <span className="ml-1 text-slate-400">({p.operation_number})</span>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-bold">
                        <span className={p.is_voided ? 'line-through text-rose-600' : ''}>
                          {formatCurrency(p.amount)}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={p.is_voided ? 'anulado' : 'valido'} size="xs" />
                        {p.void_reason && (
                          <p className="text-[11px] text-rose-700">{p.void_reason}</p>
                        )}
                      </td>
                      {isAdmin && (
                        <td className="whitespace-nowrap px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() =>
                                api
                                  .openPdf(`/api/v1/payments/${p.id}/receipt`, {
                                    fallbackFilename: `recibo-${p.receipt_number}.pdf`,
                                  })
                                  .catch((e) => toast.error(e.message))
                              }
                              className="rounded-lg border border-slate-200 px-2 py-1 text-xs font-semibold hover:bg-slate-100"
                            >
                              <FileDown className="inline h-3.5 w-3.5 text-brand-600" /> PDF
                            </button>
                            {(p.has_voucher || p.voucher_url) && (
                              <button
                                type="button"
                                onClick={() => openVoucher(p.id)}
                                className="rounded-lg border border-sky-200 bg-sky-50 p-1.5 text-sky-700"
                                title="Ver comprobante"
                              >
                                <ImageIcon className="h-3.5 w-3.5" />
                              </button>
                            )}
                            {!p.is_voided && !p.is_internal && (
                              <button
                                type="button"
                                onClick={() => {
                                  setVoidTarget(p);
                                  setVoidReason('');
                                }}
                                className="rounded-lg border border-rose-200 p-1.5 text-rose-600 hover:bg-rose-50"
                                title="Anular pago"
                              >
                                <Ban className="h-3.5 w-3.5" />
                              </button>
                            )}
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === 'deliveries' && (
        <div className="card overflow-hidden">
          {(client.deliveries || []).length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-500">
              No hay entregas registradas para este cliente.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Fecha</th>
                    <th className="px-4 py-3">Estado</th>
                    <th className="px-4 py-3">Hora entrega</th>
                    <th className="px-4 py-3">Detalle</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {client.deliveries.map((d) => (
                    <tr key={d.id}>
                      <td className="whitespace-nowrap px-4 py-3 font-semibold">
                        {formatDate(d.delivery_date)}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={d.status} size="xs" />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        {d.delivered_at ? formatTime(d.delivered_at) : '—'}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        {d.failure_reason ||
                          (d.rescheduled_to_date
                            ? `Reprogramada al ${formatDate(d.rescheduled_to_date)}`
                            : d.notes || '—')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Modals for Admin actions */}
      <Modal open={assignOpen} onClose={() => setAssignOpen(false)} title="Asignar plan">
        <form onSubmit={submitAssign} className="space-y-4">
          <div>
            <label className="label-field">Plan *</label>
            <select
              required
              value={assignForm.plan_id}
              onChange={(e) => setAssignForm((f) => ({ ...f, plan_id: e.target.value }))}
              className="input-field"
            >
              <option value="">Selecciona un plan...</option>
              {plans.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} — {formatCurrency(p.price)} ({DURATION_LABELS[p.duration_type]})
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
          {Number(client.credit_balance) > 0 && (
            <label className="flex items-center gap-2 text-xs font-semibold text-emerald-800">
              <input
                type="checkbox"
                checked={assignForm.apply_credit}
                onChange={(e) => setAssignForm((f) => ({ ...f, apply_credit: e.target.checked }))}
              />
              Aplicar saldo a favor ({formatCurrency(client.credit_balance)})
            </label>
          )}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setAssignOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Guardando...' : 'Asignar plan'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={payOpen} onClose={() => setPayOpen(false)} title="Registrar pago">
        <form onSubmit={submitPayment} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="label-field">Monto (S/) *</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={payForm.amount}
                onChange={(e) => setPayForm((f) => ({ ...f, amount: e.target.value }))}
                className="input-field"
              />
            </div>
            <div>
              <label className="label-field">Fecha *</label>
              <input
                type="date"
                required
                value={payForm.payment_date}
                onChange={(e) => setPayForm((f) => ({ ...f, payment_date: e.target.value }))}
                className="input-field"
              />
            </div>
            <div>
              <label className="label-field">Método *</label>
              <select
                value={payForm.method}
                onChange={(e) => setPayForm((f) => ({ ...f, method: e.target.value }))}
                className="input-field"
              >
                {['efectivo', 'yape', 'plin', 'transferencia'].map((m) => (
                  <option key={m} value={m}>
                    {PAYMENT_METHOD_LABELS[m]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-field">N° operación</label>
              <input
                type="text"
                value={payForm.operation_number}
                onChange={(e) => setPayForm((f) => ({ ...f, operation_number: e.target.value }))}
                className="input-field"
              />
            </div>
          </div>
          <div>
            <label className="label-field">Comprobante (opcional)</label>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setVoucherFile(e.target.files?.[0] || null)}
              className="input-field text-xs"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setPayOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Registrando...' : 'Guardar pago'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={suspendOpen} onClose={() => setSuspendOpen(false)} title="Suspender suscripción">
        <form onSubmit={submitSuspend} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-field">Inicio *</label>
              <input
                type="date"
                required
                value={suspendForm.start_date}
                onChange={(e) => setSuspendForm((f) => ({ ...f, start_date: e.target.value }))}
                className="input-field"
              />
            </div>
            <div>
              <label className="label-field">Fin *</label>
              <input
                type="date"
                required
                value={suspendForm.end_date}
                onChange={(e) => setSuspendForm((f) => ({ ...f, end_date: e.target.value }))}
                className="input-field"
              />
            </div>
          </div>
          <div>
            <label className="label-field">Motivo *</label>
            <input
              type="text"
              required
              value={suspendForm.reason}
              onChange={(e) => setSuspendForm((f) => ({ ...f, reason: e.target.value }))}
              className="input-field"
              placeholder="Viaje / enfermedad"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setSuspendOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Aplicando...' : 'Confirmar'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={changeOpen} onClose={() => setChangeOpen(false)} title="Cambiar de plan">
        <form onSubmit={submitChangePlan} className="space-y-4">
          <div>
            <label className="label-field">Nuevo plan *</label>
            <select
              required
              value={newPlanId}
              onChange={(e) => setNewPlanId(e.target.value)}
              className="input-field"
            >
              <option value="">Selecciona...</option>
              {plans
                .filter((p) => p.id !== sub?.plan_id)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} — {formatCurrency(p.price)}
                  </option>
                ))}
            </select>
          </div>
          {prorationPreview && !prorationPreview.error && (
            <div className="rounded-xl border border-brand-200 bg-brand-50 p-3 text-xs space-y-1">
              <p>Días restantes: <strong>{prorationPreview.remainingDays}</strong></p>
              <p>Valor no usado: <strong>{formatCurrency(prorationPreview.unusedValue)}</strong></p>
              <p>Nuevo costo prorrateado: <strong>{formatCurrency(prorationPreview.newProratedCost)}</strong></p>
              <p className="font-bold">
                {prorationPreview.difference >= 0 ? 'Diferencia a pagar:' : 'Saldo a favor:'}{' '}
                {formatCurrency(Math.abs(prorationPreview.difference))}
              </p>
            </div>
          )}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setChangeOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving || !newPlanId} className="btn-primary">
              {saving ? 'Cambiando...' : 'Confirmar cambio'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(voidTarget)} onClose={() => setVoidTarget(null)} title="Anular pago">
        <form onSubmit={submitVoid} className="space-y-4">
          <div>
            <label className="label-field">Motivo obligatorio *</label>
            <input
              type="text"
              required
              minLength={3}
              value={voidReason}
              onChange={(e) => setVoidReason(e.target.value)}
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setVoidTarget(null)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-danger">
              Anular pago
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(voucherUrl)}
        onClose={() => {
          if (voucherUrl) URL.revokeObjectURL(voucherUrl);
          setVoucherUrl('');
        }}
        title="Comprobante de pago"
        size="lg"
      >
        <div className="flex justify-center">
          <img src={voucherUrl} alt="Comprobante" className="max-h-[70vh] rounded-xl object-contain" />
        </div>
      </Modal>
    </div>
  );
}
