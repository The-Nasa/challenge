import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  Ban,
  CreditCard,
  FileDown,
  Image as ImageIcon,
  MessageCircle,
  Plus,
  RefreshCw,
  Upload,
} from 'lucide-react';
import { api } from '../api/client';
import {
  PAYMENT_METHOD_LABELS,
  formatCurrency,
  formatDate,
  todayLimaISO,
} from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

const METHODS = ['efectivo', 'yape', 'plin', 'transferencia'];

export default function PaymentsPage() {
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get('tab') === 'morosos' ? 'morosos' : 'history';

  const [payments, setPayments] = useState([]);
  const [morosos, setMorosos] = useState([]);
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [filters, setFilters] = useState({
    date_from: '',
    date_to: '',
    method: '',
    include_voided: true,
  });

  // Register Payment Modal
  const [payOpen, setPayOpen] = useState(false);
  const [payForm, setPayForm] = useState({
    client_id: '',
    subscription_id: '',
    amount: '',
    payment_date: todayLimaISO(),
    method: 'yape',
    operation_number: '',
    notes: '',
  });
  const [voucherFile, setVoucherFile] = useState(null);
  const [voucherPreview, setVoucherPreview] = useState('');
  const [payError, setPayError] = useState('');
  const [saving, setSaving] = useState(false);

  // Void Modal
  const [voidTarget, setVoidTarget] = useState(null);
  const [voidReason, setVoidReason] = useState('');
  const [voidError, setVoidError] = useState('');

  // Voucher Viewer Modal
  const [voucherModalUrl, setVoucherModalUrl] = useState('');
  const [voucherModalTitle, setVoucherModalTitle] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [payList, morList, cliList] = await Promise.all([
        api.get('/api/v1/payments', {
          date_from: filters.date_from || undefined,
          date_to: filters.date_to || undefined,
          method: filters.method || undefined,
          include_voided: filters.include_voided,
        }),
        api.get('/api/v1/payments/morosos'),
        api.get('/api/v1/clients'),
      ]);
      setPayments(Array.isArray(payList) ? payList : []);
      setMorosos(Array.isArray(morList) ? morList : []);
      setClients(Array.isArray(cliList) ? cliList : []);
    } catch (err) {
      toast.error(err.message || 'No se pudieron cargar los pagos.');
    } finally {
      setLoading(false);
    }
  }, [filters, toast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const setTab = (tabName) => {
    if (tabName === 'morosos') {
      setSearchParams({ tab: 'morosos' });
    } else {
      setSearchParams({});
    }
  };

  const openNewPayment = (prefill = {}) => {
    setPayForm({
      client_id: prefill.client_id ? String(prefill.client_id) : '',
      subscription_id: prefill.subscription_id ? String(prefill.subscription_id) : '',
      amount: prefill.amount ? String(prefill.amount) : '',
      payment_date: todayLimaISO(),
      method: 'yape',
      operation_number: '',
      notes: '',
    });
    setVoucherFile(null);
    setVoucherPreview('');
    setPayError('');
    setPayOpen(true);
  };

  const selectedClient = clients.find((c) => String(c.id) === String(payForm.client_id));

  const onFileSelect = (file) => {
    if (!file) {
      setVoucherFile(null);
      setVoucherPreview('');
      return;
    }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      setPayError('Solo se permiten imágenes JPG, PNG o WEBP.');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setPayError('El comprobante no debe superar los 5 MB.');
      return;
    }
    setPayError('');
    setVoucherFile(file);
    setVoucherPreview(URL.createObjectURL(file));
  };

  const submitPayment = async (e) => {
    e.preventDefault();
    setPayError('');
    const numAmount = Number(payForm.amount);
    if (!payForm.client_id) {
      setPayError('Selecciona un cliente.');
      return;
    }
    if (!numAmount || numAmount <= 0) {
      setPayError('Ingresa un monto mayor a S/ 0.00.');
      return;
    }

    setSaving(true);
    try {
      const payload = {
        client_id: Number(payForm.client_id),
        subscription_id: payForm.subscription_id ? Number(payForm.subscription_id) : null,
        amount: Math.round(numAmount * 100) / 100,
        payment_date: payForm.payment_date,
        method: payForm.method,
        operation_number: payForm.operation_number.trim(),
        notes: payForm.notes.trim(),
      };
      const res = await api.post('/api/v1/payments', payload);
      const paymentId = res?.payment?.id;

      if (voucherFile && paymentId) {
        const fd = new FormData();
        fd.append('file', voucherFile);
        try {
          await api.upload(`/api/v1/payments/${paymentId}/voucher`, fd);
        } catch (upErr) {
          toast.warning(`Pago guardado, pero falló la subida del comprobante: ${upErr.message}`);
        }
      }

      let msg = `Pago ${res?.payment?.receipt_number || ''} registrado correctamente.`;
      if (Number(res?.payment?.credit_generated || 0) > 0) {
        msg += ` Excedente a saldo a favor: ${formatCurrency(res.payment.credit_generated)}.`;
      }
      toast.success(msg);
      setPayOpen(false);
      await loadData();
    } catch (err) {
      setPayError(err.message || 'No se pudo registrar el pago.');
    } finally {
      setSaving(false);
    }
  };

  const uploadVoucherLater = async (paymentId, file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      await api.upload(`/api/v1/payments/${paymentId}/voucher`, fd);
      toast.success('Comprobante adjuntado correctamente.');
      await loadData();
    } catch (err) {
      toast.error(err.message || 'No se pudo adjuntar el comprobante.');
    }
  };

  const viewVoucher = async (payment) => {
    try {
      const blobUrl = await api.fetchBlobUrl(`/api/v1/payments/${payment.id}/voucher`);
      setVoucherModalTitle(`Comprobante — ${payment.receipt_number}`);
      setVoucherModalUrl(blobUrl);
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar el comprobante.');
    }
  };

  const closeVoucherModal = () => {
    if (voucherModalUrl) URL.revokeObjectURL(voucherModalUrl);
    setVoucherModalUrl('');
  };

  const downloadReceipt = async (payment) => {
    try {
      await api.openPdf(`/api/v1/payments/${payment.id}/receipt`, {
        fallbackFilename: `recibo-${payment.receipt_number}.pdf`,
      });
    } catch (err) {
      toast.error(err.message || 'No se pudo generar el recibo PDF.');
    }
  };

  const submitVoid = async (e) => {
    e.preventDefault();
    setVoidError('');
    if (voidReason.trim().length < 3) {
      setVoidError('Ingresa un motivo de al menos 3 caracteres.');
      return;
    }
    setSaving(true);
    try {
      await api.post(`/api/v1/payments/${voidTarget.id}/void`, {
        void_reason: voidReason.trim(),
      });
      toast.success(`Pago ${voidTarget.receipt_number} anulado y saldos recalculados.`);
      setVoidTarget(null);
      setVoidReason('');
      await loadData();
    } catch (err) {
      setVoidError(err.message || 'No se pudo anular el pago.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Pagos y Morosos
          </h1>
          <p className="text-sm text-slate-500">
            Registro de pagos, comprobantes, recibos PDF, anulaciones y cobranza por WhatsApp
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" onClick={loadData} className="btn-secondary py-2">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button type="button" onClick={() => openNewPayment()} className="btn-primary">
            <Plus className="h-4 w-4" />
            Registrar pago
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
        <button
          type="button"
          onClick={() => setTab('history')}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-bold transition ${
            activeTab === 'history'
              ? 'bg-brand-600 text-white shadow-sm'
              : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <CreditCard className="h-4 w-4" />
          Historial de pagos
        </button>
        <button
          type="button"
          onClick={() => setTab('morosos')}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-bold transition ${
            activeTab === 'morosos'
              ? 'bg-rose-600 text-white shadow-sm'
              : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <AlertTriangle className="h-4 w-4" />
          Morosos
          <span
            className={`rounded-full px-1.5 py-0.5 text-[10px] font-extrabold ${
              activeTab === 'morosos'
                ? 'bg-white/20 text-white'
                : 'bg-rose-100 text-rose-700'
            }`}
          >
            {morosos.length}
          </span>
        </button>
      </div>

      {activeTab === 'history' ? (
        <>
          {/* Filters */}
          <div className="card p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div>
                <label className="label-field">Desde</label>
                <input
                  type="date"
                  value={filters.date_from}
                  onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Hasta</label>
                <input
                  type="date"
                  value={filters.date_to}
                  onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Método</label>
                <select
                  value={filters.method}
                  onChange={(e) => setFilters((f) => ({ ...f, method: e.target.value }))}
                  className="input-field"
                >
                  <option value="">Todos</option>
                  {METHODS.map((m) => (
                    <option key={m} value={m}>
                      {PAYMENT_METHOD_LABELS[m]}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex items-end">
                <label className="flex h-[42px] w-full cursor-pointer items-center gap-2 rounded-xl border border-slate-200 px-3 text-xs font-semibold text-slate-700">
                  <input
                    type="checkbox"
                    checked={filters.include_voided}
                    onChange={(e) =>
                      setFilters((f) => ({ ...f, include_voided: e.target.checked }))
                    }
                    className="rounded text-brand-600 focus:ring-brand-500"
                  />
                  Incluir anulados
                </label>
              </div>
              <div className="flex items-end">
                <button
                  type="button"
                  onClick={() =>
                    setFilters({ date_from: '', date_to: '', method: '', include_voided: true })
                  }
                  className="btn-secondary w-full"
                >
                  Limpiar filtros
                </button>
              </div>
            </div>
          </div>

          {/* Payments List */}
          <div className="card overflow-hidden">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">Cargando pagos...</div>
            ) : payments.length === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">
                No se encontraron pagos registrados.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Recibo / Fecha</th>
                      <th className="px-4 py-3">Cliente</th>
                      <th className="px-4 py-3">Método / Op.</th>
                      <th className="px-4 py-3 text-right">Monto</th>
                      <th className="px-4 py-3">Estado</th>
                      <th className="px-4 py-3 text-right">Acciones</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {payments.map((p) => (
                      <tr
                        key={p.id}
                        className={p.is_voided ? 'bg-rose-50/30 opacity-75' : 'hover:bg-slate-50/70'}
                      >
                        <td className="whitespace-nowrap px-4 py-3">
                          <p className="font-mono text-xs font-bold text-slate-900">
                            {p.receipt_number}
                          </p>
                          <p className="text-xs text-slate-500">{formatDate(p.payment_date)}</p>
                        </td>
                        <td className="px-4 py-3">
                          <Link
                            to={`/clientes/${p.client_id}`}
                            className="font-bold text-slate-900 hover:text-brand-600"
                          >
                            {p.client_name}
                          </Link>
                          <p className="text-xs text-slate-500">
                            {p.plan_name || 'Pago adelantado / saldo a favor'}
                          </p>
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-xs">
                          <p className="font-semibold text-slate-800">
                            {PAYMENT_METHOD_LABELS[p.method] || p.method}
                          </p>
                          {p.operation_number && (
                            <p className="text-slate-500">N° {p.operation_number}</p>
                          )}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-right">
                          <p
                            className={`font-extrabold ${
                              p.is_voided ? 'line-through text-rose-600' : 'text-slate-900'
                            }`}
                          >
                            {formatCurrency(p.amount)}
                          </p>
                          {Number(p.credit_generated || 0) > 0 && (
                            <p className="text-[11px] font-semibold text-emerald-600">
                              +{formatCurrency(p.credit_generated)} saldo
                            </p>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={p.is_voided ? 'anulado' : 'valido'} size="xs" />
                          {p.is_voided && p.void_reason && (
                            <p className="mt-1 max-w-[180px] text-[11px] text-rose-700">
                              {p.void_reason}
                            </p>
                          )}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => downloadReceipt(p)}
                              className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                              title="Descargar recibo PDF"
                            >
                              <span className="inline-flex items-center gap-1">
                                <FileDown className="h-3.5 w-3.5 text-brand-600" />
                                PDF
                              </span>
                            </button>

                            {p.has_voucher ? (
                              <button
                                type="button"
                                onClick={() => viewVoucher(p)}
                                className="rounded-lg border border-sky-200 bg-sky-50 p-1.5 text-sky-700 hover:bg-sky-100"
                                title="Ver comprobante"
                              >
                                <ImageIcon className="h-3.5 w-3.5" />
                              </button>
                            ) : (
                              !p.is_voided && (
                                <label
                                  className="cursor-pointer rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100"
                                  title="Adjuntar comprobante"
                                >
                                  <Upload className="h-3.5 w-3.5" />
                                  <input
                                    type="file"
                                    accept="image/jpeg,image/png,image/webp"
                                    className="hidden"
                                    onChange={(e) => {
                                      const f = e.target.files?.[0];
                                      if (f) uploadVoucherLater(p.id, f);
                                      e.target.value = '';
                                    }}
                                  />
                                </label>
                              )
                            )}

                            {!p.is_voided && !p.is_internal && (
                              <button
                                type="button"
                                onClick={() => {
                                  setVoidTarget(p);
                                  setVoidReason('');
                                  setVoidError('');
                                }}
                                className="rounded-lg border border-rose-200 p-1.5 text-rose-600 hover:bg-rose-50"
                                title="Anular pago"
                              >
                                <Ban className="h-3.5 w-3.5" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      ) : (
        /* Morosos Tab (RF-28, RF-41) */
        <div className="space-y-3">
          {loading ? (
            <div className="card p-8 text-center text-sm text-slate-500">Cargando morosos...</div>
          ) : morosos.length === 0 ? (
            <div className="card p-10 text-center">
              <p className="text-base font-bold text-emerald-700">
                ¡Sin clientes morosos actualmente!
              </p>
              <p className="mt-1 text-sm text-slate-500">
                Todos los clientes activos están al día con sus pagos.
              </p>
            </div>
          ) : (
            morosos.map((m) => (
              <div
                key={`${m.client_id}-${m.subscription_id}`}
                className="card flex flex-col justify-between gap-3 border-rose-200/70 p-4 sm:flex-row sm:items-center"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      to={`/clientes/${m.client_id}`}
                      className="text-base font-extrabold text-slate-900 hover:text-brand-600"
                    >
                      {m.full_name}
                    </Link>
                    <span className="rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-extrabold text-rose-700">
                      {m.days_overdue} día(s) de atraso
                    </span>
                    <StatusBadge status={m.subscription_status} size="xs" />
                  </div>
                  <p className="text-xs text-slate-600">
                    DNI: {m.dni} • Cel: {m.phone} • Plan: <strong>{m.plan_name}</strong> (fin:{' '}
                    {formatDate(m.end_date)})
                  </p>
                  <p className="text-sm font-extrabold text-rose-700">
                    Deuda pendiente: {formatCurrency(m.pending_balance)}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {m.whatsapp_collection_url && (
                    <a
                      href={m.whatsapp_collection_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-whatsapp py-2 text-xs"
                    >
                      <MessageCircle className="h-4 w-4" />
                      Cobrar por WhatsApp
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      openNewPayment({
                        client_id: m.client_id,
                        subscription_id: m.subscription_id,
                        amount: Number(m.pending_balance) > 0 ? m.pending_balance : '',
                      })
                    }
                    className="btn-primary py-2 text-xs"
                  >
                    <CreditCard className="h-4 w-4" />
                    Registrar pago
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Modal: Registrar Pago (RF-22..RF-25, RF-29) */}
      <Modal
        open={payOpen}
        onClose={() => setPayOpen(false)}
        title="Registrar pago"
        subtitle="Soporta pagos completos, parciales o adelantados (excedente pasa a saldo a favor)"
        size="lg"
      >
        <form onSubmit={submitPayment} className="space-y-4">
          {payError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {payError}
            </div>
          )}

          <div>
            <label className="label-field">Cliente *</label>
            <select
              required
              value={payForm.client_id}
              onChange={(e) => {
                const cid = e.target.value;
                const cli = clients.find((c) => String(c.id) === cid);
                setPayForm((f) => ({
                  ...f,
                  client_id: cid,
                  subscription_id: cli?.current_subscription?.id
                    ? String(cli.current_subscription.id)
                    : '',
                  amount:
                    Number(cli?.pending_debt || 0) > 0 ? String(cli.pending_debt) : f.amount,
                }));
              }}
              className="input-field"
            >
              <option value="">Selecciona un cliente...</option>
              {clients.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} (DNI {c.dni})
                  {Number(c.pending_debt) > 0
                    ? ` — Deuda: ${formatCurrency(c.pending_debt)}`
                    : ' — Al día'}
                </option>
              ))}
            </select>
          </div>

          {selectedClient && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs">
              <span>
                Deuda pendiente:{' '}
                <strong className="text-rose-700">
                  {formatCurrency(selectedClient.pending_debt)}
                </strong>
              </span>
              <span>
                Saldo a favor actual:{' '}
                <strong className="text-emerald-700">
                  {formatCurrency(selectedClient.credit_balance)}
                </strong>
              </span>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="label-field">Monto recibido (S/) *</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={payForm.amount}
                onChange={(e) => setPayForm((f) => ({ ...f, amount: e.target.value }))}
                placeholder="150.00"
                className="input-field"
              />
            </div>

            <div>
              <label className="label-field">Fecha de pago *</label>
              <input
                type="date"
                required
                value={payForm.payment_date}
                onChange={(e) => setPayForm((f) => ({ ...f, payment_date: e.target.value }))}
                className="input-field"
              />
            </div>

            <div>
              <label className="label-field">Método de pago *</label>
              <select
                value={payForm.method}
                onChange={(e) => setPayForm((f) => ({ ...f, method: e.target.value }))}
                className="input-field"
              >
                {METHODS.map((m) => (
                  <option key={m} value={m}>
                    {PAYMENT_METHOD_LABELS[m]}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="label-field">N° de operación / referencia</label>
              <input
                type="text"
                value={payForm.operation_number}
                onChange={(e) => setPayForm((f) => ({ ...f, operation_number: e.target.value }))}
                placeholder="Ej. YAPE-998877"
                className="input-field"
              />
            </div>
          </div>

          {selectedClient &&
            Number(payForm.amount) > Number(selectedClient.pending_debt || 0) && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
                El excedente de{' '}
                {formatCurrency(
                  Number(payForm.amount) - Number(selectedClient.pending_debt || 0)
                )}{' '}
                se acreditará automáticamente al saldo a favor del cliente (RF-29).
              </div>
            )}

          <div>
            <label className="label-field">Foto del comprobante (JPG/PNG/WEBP, máx. 5 MB)</label>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => onFileSelect(e.target.files?.[0])}
              className="block w-full rounded-xl border border-dashed border-slate-300 bg-slate-50 px-3 py-2.5 text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-600 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:file:bg-brand-700"
            />
            {voucherPreview && (
              <img
                src={voucherPreview}
                alt="Vista previa comprobante"
                className="mt-2 max-h-40 rounded-xl border border-slate-200 object-contain"
              />
            )}
          </div>

          <div>
            <label className="label-field">Notas (opcional)</label>
            <input
              type="text"
              value={payForm.notes}
              onChange={(e) => setPayForm((f) => ({ ...f, notes: e.target.value }))}
              placeholder="Ej. Pago completo de pensión"
              className="input-field"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setPayOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Registrando...' : 'Registrar pago'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Anular pago (RF-26) */}
      <Modal
        open={Boolean(voidTarget)}
        onClose={() => setVoidTarget(null)}
        title="Anular pago"
        subtitle={
          voidTarget
            ? `${voidTarget.receipt_number} • ${formatCurrency(voidTarget.amount)} (${voidTarget.client_name})`
            : ''
        }
      >
        <form onSubmit={submitVoid} className="space-y-4">
          {voidError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {voidError}
            </div>
          )}
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            Al anular este pago se excluirá de los ingresos, se recalculará el saldo pendiente de la
            suscripción y quedará registrado en la auditoría.
          </div>
          <div>
            <label className="label-field">Motivo obligatorio (mín. 3 caracteres) *</label>
            <input
              type="text"
              required
              minLength={3}
              value={voidReason}
              onChange={(e) => setVoidReason(e.target.value)}
              placeholder="Ej. Error en monto digitado / Operación duplicada"
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setVoidTarget(null)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-danger">
              {saving ? 'Anulando...' : 'Confirmar anulación'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal: Ver comprobante */}
      <Modal
        open={Boolean(voucherModalUrl)}
        onClose={closeVoucherModal}
        title={voucherModalTitle || 'Comprobante de pago'}
        size="lg"
      >
        <div className="flex justify-center">
          <img
            src={voucherModalUrl}
            alt="Comprobante de pago"
            className="max-h-[70vh] rounded-xl object-contain"
          />
        </div>
      </Modal>
    </div>
  );
}
