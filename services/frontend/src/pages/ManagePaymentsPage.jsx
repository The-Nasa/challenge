import { useCallback, useEffect, useState } from 'react';
import {
  CreditCard,
  Download,
  RotateCcw,
  Image as ImageIcon,
  Upload,
  RefreshCw,
} from 'lucide-react';
import { paymentsApi } from '../api/paymentsApi';
import { eventsApi } from '../api/eventsApi';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { PAYMENT_METHODS, getPaymentMethodLabel } from '../utils/constants';
import { formatCurrency, formatDateTimePE } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import ConfirmReasonModal from '../components/ConfirmReasonModal';
import EmptyState from '../components/EmptyState';
import { SkeletonTable } from '../components/Skeleton';

export default function ManagePaymentsPage() {
  const { user } = useAuth();
  const toast = useToast();
  const isAdmin = user?.role === 'admin';

  const [payments, setPayments] = useState([]);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);

  const [eventId, setEventId] = useState('');
  const [method, setMethod] = useState('');
  const [status, setStatus] = useState('');

  const [voucherModal, setVoucherModal] = useState(null);
  const [refundTarget, setRefundTarget] = useState(null);
  const [refunding, setRefunding] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [payData, evData] = await Promise.all([
        paymentsApi.listPayments({
          event_id: eventId || undefined,
          payment_method: method || undefined,
          status: status || undefined,
        }),
        eventsApi.listEvents(),
      ]);
      setPayments(Array.isArray(payData) ? payData : []);
      setEvents(Array.isArray(evData) ? evData : []);
    } catch (err) {
      toast.error(err.detail || 'No se pudieron cargar los pagos.');
    } finally {
      setLoading(false);
    }
  }, [eventId, method, status, toast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleDownloadReceipt = async (p) => {
    try {
      await paymentsApi.downloadReceiptPdf(p.id, p.receipt_number);
      toast.success('Boleta PDF descargada');
    } catch (err) {
      toast.error(err.detail || 'No se pudo descargar la boleta.');
    }
  };

  const handleUploadVoucher = async (paymentId, file) => {
    if (!file) return;
    try {
      await paymentsApi.uploadVoucher(paymentId, file);
      toast.success('Comprobante adjuntado correctamente');
      loadData();
    } catch (err) {
      toast.error(err.detail || 'Error al subir comprobante.');
    }
  };

  const handleRefund = async (reason) => {
    if (!refundTarget) return;
    setRefunding(true);
    try {
      await paymentsApi.refundPayment(refundTarget.id, reason);
      toast.success('Reembolso ejecutado: tickets QR invalidados y aforo actualizado.');
      setRefundTarget(null);
      loadData();
    } catch (err) {
      toast.error(err.detail || 'No se pudo procesar el reembolso.');
    } finally {
      setRefunding(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
            Control Financiero
          </p>
          <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">
            Pagos y Reembolsos
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Consulta boletas, verifica comprobantes adjuntos y gestiona devoluciones con auditoría.
          </p>
        </div>
        <button type="button" onClick={loadData} className="tw-btn-secondary">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Actualizar
        </button>
      </div>

      {/* Filters */}
      <div className="tw-card p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <select value={eventId} onChange={(e) => setEventId(e.target.value)} className="tw-input">
          <option value="">Todos los eventos</option>
          {events.map((ev) => (
            <option key={ev.id} value={ev.id}>
              {ev.title}
            </option>
          ))}
        </select>
        <select value={method} onChange={(e) => setMethod(e.target.value)} className="tw-input">
          <option value="">Todos los métodos</option>
          {PAYMENT_METHODS.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="tw-input">
          <option value="">Todos los estados</option>
          <option value="confirmado">Confirmado</option>
          <option value="reembolsado">Reembolsado</option>
        </select>
      </div>

      {loading ? (
        <SkeletonTable rows={6} />
      ) : payments.length === 0 ? (
        <EmptyState
          icon={CreditCard}
          title="No se encontraron pagos"
          description="Ajusta los filtros o espera a que ingresen nuevas compras confirmadas."
        />
      ) : (
        <div className="tw-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-stone-50 border-b border-stone-200 text-xs uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Boleta / Fecha</th>
                  <th className="px-4 py-3">Comprador</th>
                  <th className="px-4 py-3">Evento / Zona</th>
                  <th className="px-4 py-3">Método / Op.</th>
                  <th className="px-4 py-3 text-right">Monto</th>
                  <th className="px-4 py-3">Estado</th>
                  <th className="px-4 py-3 text-right">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {payments.map((p) => (
                  <tr key={p.id} className="hover:bg-stone-50/70">
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <p className="font-mono font-bold text-slate-900">{p.receipt_number}</p>
                      <p className="text-xs text-slate-500">{formatDateTimePE(p.paid_at)}</p>
                    </td>
                    <td className="px-4 py-3.5">
                      <p className="font-semibold text-slate-900">{p.buyer_name}</p>
                      <p className="text-xs text-slate-500">{p.buyer_email}</p>
                    </td>
                    <td className="px-4 py-3.5">
                      <p className="font-semibold text-slate-900 max-w-[220px] truncate">
                        {p.event_title}
                      </p>
                      <p className="text-xs text-slate-500">
                        {p.zone_name} × {p.quantity}
                      </p>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <p className="font-semibold text-slate-800">
                        {getPaymentMethodLabel(p.payment_method)}
                      </p>
                      <p className="font-mono text-xs text-slate-500">{p.operation_number}</p>
                    </td>
                    <td className="px-4 py-3.5 text-right whitespace-nowrap">
                      <p className="tabular-price font-bold text-slate-900">
                        {formatCurrency(p.amount)}
                      </p>
                      {Number(p.discount_amount) > 0 && (
                        <p className="text-[11px] text-emerald-700 font-mono">
                          Desc. -{formatCurrency(p.discount_amount)}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={p.status} />
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center justify-end gap-1.5">
                        {p.voucher_url ? (
                          <button
                            type="button"
                            onClick={() => setVoucherModal(p)}
                            title="Ver comprobante adjunto"
                            className="p-2 rounded-lg border border-stone-200 hover:bg-stone-100 text-slate-700"
                          >
                            <ImageIcon className="w-4 h-4" />
                          </button>
                        ) : (
                          <label
                            title="Adjuntar comprobante"
                            className="p-2 rounded-lg border border-stone-200 hover:bg-stone-100 text-slate-500 cursor-pointer"
                          >
                            <Upload className="w-4 h-4" />
                            <input
                              type="file"
                              accept="image/png,image/jpeg,image/webp"
                              className="hidden"
                              onChange={(e) => handleUploadVoucher(p.id, e.target.files?.[0])}
                            />
                          </label>
                        )}

                        <button
                          type="button"
                          onClick={() => handleDownloadReceipt(p)}
                          title="Descargar Boleta PDF"
                          className="p-2 rounded-lg border border-stone-200 hover:bg-stone-100 text-slate-700"
                        >
                          <Download className="w-4 h-4" />
                        </button>

                        {isAdmin && p.status === 'confirmado' && (
                          <button
                            type="button"
                            onClick={() => setRefundTarget(p)}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-bold bg-red-50 text-red-700 border border-red-200 hover:bg-red-100"
                          >
                            <RotateCcw className="w-3.5 h-3.5" />
                            Reembolsar
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Voucher Preview Modal */}
      <Modal
        open={Boolean(voucherModal)}
        onClose={() => setVoucherModal(null)}
        title={`Comprobante — ${voucherModal?.receipt_number || ''}`}
        subtitle={`${getPaymentMethodLabel(voucherModal?.payment_method)} • Op. ${voucherModal?.operation_number || ''}`}
        maxWidth="max-w-lg"
      >
        {voucherModal?.voucher_url && (
          <img
            src={voucherModal.voucher_url}
            alt="Voucher de pago"
            className="w-full max-h-[65vh] object-contain rounded-xl border border-stone-200 bg-stone-50"
          />
        )}
      </Modal>

      {/* Admin Refund Modal with Mandatory Reason (RF-26) */}
      <ConfirmReasonModal
        open={Boolean(refundTarget)}
        onClose={() => setRefundTarget(null)}
        onConfirm={handleRefund}
        title={`Reembolsar ${refundTarget?.receipt_number || ''}`}
        description={`Se reembolsará ${formatCurrency(refundTarget?.amount)} de la orden ${refundTarget?.order_code}. Todos los tickets QR serán invalidados inmediatamente y el aforo se liberará si el evento no ha finalizado.`}
        confirmLabel="Confirmar reembolso"
        reasonLabel="Motivo de reembolso (obligatorio)"
        reasonPlaceholder="Ej. Solicitud del cliente antes del evento / evento reprogramado..."
        minReasonLength={5}
        requireReason
        loading={refunding}
        danger
      />
    </div>
  );
}
