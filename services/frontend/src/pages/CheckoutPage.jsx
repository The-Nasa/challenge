import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Clock,
  Tag,
  Upload,
  CheckCircle2,
  CreditCard,
  Smartphone,
  Building2,
  Download,
  Ticket,
  XCircle,
  AlertTriangle,
  ArrowRight,
  QrCode,
} from 'lucide-react';
import { ticketsApi } from '../api/ticketsApi';
import { paymentsApi } from '../api/paymentsApi';
import { useCountdown } from '../hooks/useCountdown';
import { useToast } from '../context/ToastContext';
import { PAYMENT_METHODS } from '../utils/constants';
import { formatCurrency, formatDateTimePE } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import TicketStubCard from '../components/TicketStubCard';
import Modal from '../components/Modal';
import ConfirmReasonModal from '../components/ConfirmReasonModal';

const METHOD_ICON = {
  yape: Smartphone,
  plin: Smartphone,
  tarjeta: CreditCard,
  transferencia: Building2,
};

export default function CheckoutPage() {
  const { orderId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Payment form state
  const [paymentMethod, setPaymentMethod] = useState('yape');
  const [operationNumber, setOperationNumber] = useState('');
  const [voucherFile, setVoucherFile] = useState(null);

  // Coupon state
  const [couponInput, setCouponInput] = useState('');
  const [appliedCoupon, setAppliedCoupon] = useState(null); // { code, discount_amount, final_amount }
  const [validatingCoupon, setValidatingCoupon] = useState(false);

  // Submission / post-payment state
  const [paying, setPaying] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [cancelModalOpen, setCancelModalOpen] = useState(false);
  const [confirmedPayment, setConfirmedPayment] = useState(null);
  const [emittedTickets, setEmittedTickets] = useState([]);
  const [qrModal, setQrModal] = useState(null);

  const loadOrder = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await ticketsApi.getOrder(orderId);
      setOrder(data);
      if (data.coupon_code) {
        setCouponInput(data.coupon_code);
        setAppliedCoupon({
          code: data.coupon_code,
          discount_amount: Number(data.discount_amount || 0),
          final_amount: Number(data.total_amount),
        });
      }
      if (Array.isArray(data.tickets) && data.tickets.length > 0) {
        setEmittedTickets(data.tickets);
      }
    } catch (err) {
      setError(err.detail || 'No se pudo cargar la orden de compra.');
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    loadOrder();
  }, [loadOrder]);

  const isPending = order?.status === 'pendiente_pago';
  const countdown = useCountdown(isPending ? order?.expires_at : null);

  const subtotal = Number(order?.subtotal_amount ?? 0);
  const discount = appliedCoupon
    ? Number(appliedCoupon.discount_amount || 0)
    : Number(order?.discount_amount || 0);
  const finalAmount = appliedCoupon
    ? Number(appliedCoupon.final_amount)
    : Number(order?.total_amount ?? Math.max(0, subtotal - discount));

  const handleValidateCoupon = async () => {
    const code = couponInput.trim().toUpperCase();
    if (!code) {
      setAppliedCoupon(null);
      return;
    }
    setValidatingCoupon(true);
    try {
      const res = await paymentsApi.validateCoupon({
        code,
        event_id: order.event_id,
        subtotal,
      });
      if (res.valid) {
        setAppliedCoupon({
          code,
          discount_amount: Number(res.discount_amount || 0),
          final_amount: Number(res.final_amount ?? Math.max(0, subtotal - Number(res.discount_amount || 0))),
        });
        toast.success(`Cupón ${code} aplicado: -${formatCurrency(res.discount_amount)}`);
      } else {
        setAppliedCoupon(null);
        toast.error(res.message || res.reason || 'Cupón no válido para esta orden.');
      }
    } catch (err) {
      setAppliedCoupon(null);
      toast.error(err.detail || 'No se pudo validar el cupón.');
    } finally {
      setValidatingCoupon(false);
    }
  };

  const handlePaySubmit = async (e) => {
    e.preventDefault();
    if (!isPending || countdown.isExpired) {
      toast.error('Esta reserva ha expirado. Genera una nueva reserva desde el evento.');
      loadOrder();
      return;
    }
    if (operationNumber.trim().length < 3) {
      toast.error('Ingresa un número de operación válido (mínimo 3 caracteres).');
      return;
    }

    setPaying(true);
    try {
      const payload = {
        order_id: order.id,
        payment_method: paymentMethod,
        operation_number: operationNumber.trim(),
        amount: Number(finalAmount.toFixed(2)),
        coupon_code: appliedCoupon?.code || order.coupon_code || null,
      };
      const res = await paymentsApi.createPayment(payload);
      const paymentObj = res.payment || res;
      const ticketsArr = res.tickets || [];

      if (voucherFile && paymentObj?.id) {
        try {
          const updatedPay = await paymentsApi.uploadVoucher(paymentObj.id, voucherFile);
          setConfirmedPayment(updatedPay || paymentObj);
        } catch (vErr) {
          setConfirmedPayment(paymentObj);
          toast.warning(
            vErr.detail || 'Pago confirmado, pero el comprobante no se pudo adjuntar (puedes subirlo después).'
          );
        }
      } else {
        setConfirmedPayment(paymentObj);
      }

      if (ticketsArr.length > 0) {
        setEmittedTickets(ticketsArr);
      }

      toast.success('¡Pago confirmado! Tus entradas QR han sido emitidas.');
      await loadOrder();
    } catch (err) {
      toast.error(err.detail || 'No se pudo confirmar el pago.');
      if (err.status === 409) {
        loadOrder();
      }
    } finally {
      setPaying(false);
    }
  };

  const handleCancelOrder = async () => {
    setCancelling(true);
    try {
      const updated = await ticketsApi.cancelOrder(order.id);
      setOrder(updated);
      setCancelModalOpen(false);
      toast.info('Reserva cancelada. Los cupos fueron liberados inmediatamente.');
    } catch (err) {
      toast.error(err.detail || 'No se pudo cancelar la reserva.');
    } finally {
      setCancelling(false);
    }
  };

  const handleDownloadReceipt = async () => {
    const pid = confirmedPayment?.id || order?.payment_id;
    if (!pid) return;
    try {
      await paymentsApi.downloadReceiptPdf(pid, confirmedPayment?.receipt_number || order?.order_code);
      toast.success('Boleta PDF descargada');
    } catch (err) {
      toast.error(err.detail || 'No se pudo descargar la boleta PDF.');
    }
  };

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto space-y-4 animate-pulse">
        <div className="h-16 bg-stone-200 rounded-2xl" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 h-96 bg-stone-200 rounded-2xl" />
          <div className="h-72 bg-stone-200 rounded-2xl" />
        </div>
      </div>
    );
  }

  if (error || !order) {
    return (
      <div className="max-w-lg mx-auto my-12 tw-card p-8 text-center">
        <XCircle className="w-12 h-12 text-red-500 mx-auto mb-3" />
        <h2 className="text-xl font-display font-bold">Orden no encontrada</h2>
        <p className="text-sm text-slate-600 mt-2">{error}</p>
        <Link to="/" className="tw-btn-dark mt-6">
          Ir al catálogo
        </Link>
      </div>
    );
  }

  const isPaid = order.status === 'pagada';
  const stepIndex = isPaid ? 3 : 2;
  const ticketsToShow = emittedTickets.length > 0 ? emittedTickets : order.tickets || [];

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Guided Checkout Stepper (Gestalt Continuity) */}
      <div className="tw-card p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3 sm:gap-6">
            {[
              { n: 1, label: 'Selección' },
              { n: 2, label: 'Pago (15 min)' },
              { n: 3, label: 'Entradas QR' },
            ].map((s, idx) => (
              <div key={s.n} className="flex items-center gap-2">
                <span
                  className={`w-7 h-7 rounded-full text-xs font-bold flex items-center justify-center ${
                    stepIndex > s.n
                      ? 'bg-emerald-600 text-white'
                      : stepIndex === s.n
                      ? 'bg-coral-600 text-white'
                      : 'bg-stone-200 text-slate-500'
                  }`}
                >
                  {stepIndex > s.n ? '✓' : s.n}
                </span>
                <span
                  className={`text-xs sm:text-sm font-semibold ${
                    stepIndex >= s.n ? 'text-slate-900' : 'text-slate-400'
                  }`}
                >
                  {s.label}
                </span>
                {idx < 2 && <span className="hidden sm:inline text-stone-300 ml-2">→</span>}
              </div>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <span className="font-mono text-xs font-bold text-slate-600">{order.order_code}</span>
            <StatusBadge status={order.status} />
          </div>
        </div>
      </div>

      {/* Live 15-Minute Countdown Banner (Nielsen Heuristic #1: Visibility of System Status) */}
      {isPending && (
        <div
          className={`rounded-2xl p-4 sm:p-5 border flex flex-wrap items-center justify-between gap-4 ${
            countdown.isExpired
              ? 'bg-red-50 border-red-300 text-red-900'
              : countdown.isUrgent
              ? 'bg-amber-50 border-amber-400 text-amber-950 animate-pulse-soft'
              : 'bg-obsidian-900 text-white border-obsidian-800'
          }`}
        >
          <div className="flex items-center gap-3">
            <Clock
              className={`w-6 h-6 shrink-0 ${
                countdown.isExpired
                  ? 'text-red-600'
                  : countdown.isUrgent
                  ? 'text-amber-600'
                  : 'text-coral-400'
              }`}
            />
            <div>
              <p className="font-display font-bold text-base">
                {countdown.isExpired
                  ? 'Tu reserva temporal expiró'
                  : 'Tiempo restante para completar el pago'}
              </p>
              <p className="text-xs opacity-80">
                {countdown.isExpired
                  ? 'Los cupos fueron liberados automáticamente. Vuelve al evento para reservar nuevamente.'
                  : 'Mantendremos tus cupos reservados mientras completas el pago exacto.'}
              </p>
            </div>
          </div>
          <div className="font-mono text-3xl font-bold tracking-wider tabular-nums px-4 py-1.5 rounded-xl bg-black/15">
            {countdown.formatted}
          </div>
        </div>
      )}

      {/* Paid Success State: Instant Emitted QR Tickets */}
      {isPaid ? (
        <div className="space-y-6">
          <div className="rounded-3xl bg-emerald-700 text-white p-6 sm:p-8 flex flex-wrap items-center justify-between gap-4 shadow-elevated">
            <div className="flex items-start gap-4">
              <CheckCircle2 className="w-10 h-10 text-emerald-200 shrink-0" />
              <div>
                <h1 className="text-2xl sm:text-3xl font-display font-bold">
                  ¡Compra confirmada y entradas emitidas!
                </h1>
                <p className="text-sm text-emerald-100 mt-1">
                  Orden <span className="font-mono font-bold">{order.order_code}</span> • Total
                  pagado: <span className="tabular-price font-bold">{formatCurrency(order.total_amount)}</span>
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              {(confirmedPayment?.id || order.payment_id) && (
                <button
                  type="button"
                  onClick={handleDownloadReceipt}
                  className="inline-flex items-center gap-2 min-h-[46px] px-4 rounded-xl bg-white text-emerald-900 font-bold text-sm hover:bg-emerald-50 transition-colors"
                >
                  <Download className="w-4 h-4" />
                  Descargar Boleta PDF
                </button>
              )}
              <Link
                to="/mis-entradas"
                className="inline-flex items-center gap-2 min-h-[46px] px-4 rounded-xl bg-emerald-900/60 hover:bg-emerald-900 text-white font-semibold text-sm border border-emerald-400/30"
              >
                <Ticket className="w-4 h-4" />
                Ir a Mis Entradas
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {ticketsToShow.map((t) => (
              <TicketStubCard
                key={t.id}
                ticket={t}
                onOpenQrModal={(ticket, qrUrl) => setQrModal({ ticket, qrUrl })}
              />
            ))}
          </div>
        </div>
      ) : !isPending ? (
        /* Cancelled / Expired / Refunded state */
        <div className="tw-card p-8 text-center space-y-4">
          <AlertTriangle className="w-12 h-12 text-amber-500 mx-auto" />
          <h2 className="text-xl font-display font-bold text-slate-900">
            Esta orden se encuentra en estado: {order.status}
          </h2>
          <p className="text-sm text-slate-600 max-w-md mx-auto">
            Ya no es posible registrar un pago sobre esta orden. Puedes volver al evento para iniciar
            una nueva reserva.
          </p>
          <div className="flex justify-center gap-3 pt-2">
            <Link to={`/eventos/${order.event_id}`} className="tw-btn-primary">
              Volver al evento
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link to="/mis-entradas" className="tw-btn-secondary">
              Ver Mis Entradas
            </Link>
          </div>
        </div>
      ) : (
        /* Pending Payment Main Form + Sticky Order Summary */
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
          <form onSubmit={handlePaySubmit} className="lg:col-span-2 space-y-6">
            {/* Coupon Box */}
            <div className="tw-card p-6 space-y-3">
              <div className="flex items-center gap-2">
                <Tag className="w-4 h-4 text-coral-600" />
                <h2 className="font-display font-bold text-base text-slate-900">
                  Cupón de descuento
                </h2>
              </div>
              <div className="flex flex-col sm:flex-row gap-2.5">
                <input
                  type="text"
                  value={couponInput}
                  onChange={(e) => setCouponInput(e.target.value.toUpperCase())}
                  placeholder="Ingresa código promocional (opcional)"
                  className="tw-input font-mono uppercase flex-1"
                />
                <button
                  type="button"
                  onClick={handleValidateCoupon}
                  disabled={validatingCoupon}
                  className="tw-btn-dark shrink-0"
                >
                  {validatingCoupon ? 'Validando...' : 'Aplicar cupón'}
                </button>
              </div>
              {appliedCoupon && (
                <p className="text-xs font-semibold text-emerald-700">
                  ✓ Cupón <span className="font-mono">{appliedCoupon.code}</span> aplicado: ahorras{' '}
                  <span className="tabular-price">{formatCurrency(appliedCoupon.discount_amount)}</span>
                </p>
              )}
            </div>

            {/* Payment Method Selector */}
            <div className="tw-card p-6 space-y-5">
              <div>
                <h2 className="font-display font-bold text-lg text-slate-900">
                  Método de pago
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Elige cómo realizar el pago exacto de{' '}
                  <strong className="tabular-price text-slate-900">{formatCurrency(finalAmount)}</strong>.
                </p>
              </div>

              <div className="grid grid-cols-2 gap-3">
                {PAYMENT_METHODS.map((m) => {
                  const Icon = METHOD_ICON[m.value] || CreditCard;
                  const active = paymentMethod === m.value;
                  return (
                    <button
                      key={m.value}
                      type="button"
                      onClick={() => setPaymentMethod(m.value)}
                      className={`text-left p-4 rounded-2xl border-2 transition-all min-h-[76px] ${
                        active
                          ? 'border-coral-600 bg-coral-50/50 shadow-sm'
                          : 'border-stone-200 bg-white hover:border-stone-400'
                      }`}
                    >
                      <div className="flex items-center gap-2 font-display font-bold text-slate-900">
                        <Icon className={`w-4 h-4 ${active ? 'text-coral-600' : 'text-slate-400'}`} />
                        <span>{m.label}</span>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-1 leading-snug">{m.hint}</p>
                    </button>
                  );
                })}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
                <div>
                  <label htmlFor="op-number" className="tw-label">
                    Nro. de operación / autorización <span className="text-red-600">*</span>
                  </label>
                  <input
                    id="op-number"
                    type="text"
                    required
                    minLength={3}
                    value={operationNumber}
                    onChange={(e) => setOperationNumber(e.target.value)}
                    placeholder="Ej. OP-984512"
                    className="tw-input font-mono"
                  />
                </div>

                <div>
                  <label className="tw-label">Monto exacto a pagar</label>
                  <div className="min-h-[44px] px-3.5 rounded-xl bg-stone-100 border border-stone-200 flex items-center justify-between">
                    <span className="text-xs text-slate-500">Total PEN</span>
                    <span className="tabular-price font-bold text-slate-900 text-base">
                      {formatCurrency(finalAmount)}
                    </span>
                  </div>
                </div>
              </div>

              {/* Optional Voucher Image Upload */}
              <div>
                <label className="tw-label">
                  Comprobante / captura de pago (PNG/JPEG/WEBP, opcional)
                </label>
                <label className="flex flex-col sm:flex-row items-center justify-between gap-3 p-4 rounded-2xl border-2 border-dashed border-stone-300 hover:border-coral-500 bg-stone-50/70 cursor-pointer transition-colors">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-white border border-stone-200 flex items-center justify-center">
                      <Upload className="w-5 h-5 text-coral-600" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-slate-800">
                        {voucherFile ? voucherFile.name : 'Adjuntar captura de Yape/Plin/Transferencia'}
                      </p>
                      <p className="text-xs text-slate-500">Máximo 5 MB • PNG, JPG o WEBP</p>
                    </div>
                  </div>
                  <span className="text-xs font-bold text-coral-600">Seleccionar archivo</span>
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="hidden"
                    onChange={(e) => setVoucherFile(e.target.files?.[0] || null)}
                  />
                </label>
              </div>

              <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-2 border-t border-stone-100">
                <button
                  type="button"
                  onClick={() => setCancelModalOpen(true)}
                  className="tw-btn-secondary text-red-700 border-red-200 hover:bg-red-50"
                >
                  Cancelar reserva
                </button>
                <button
                  type="submit"
                  disabled={paying || countdown.isExpired}
                  className="tw-btn-primary text-base flex-1 sm:flex-none sm:min-w-[260px]"
                >
                  {paying ? 'Confirmando y emitiendo QR...' : `Pagar ${formatCurrency(finalAmount)}`}
                </button>
              </div>
            </div>
          </form>

          {/* Persistent Order Summary Card (Recognition over Recall) */}
          <aside className="bg-white rounded-2xl border border-stone-200 shadow-ticket overflow-hidden lg:sticky lg:top-24">
            <div className="bg-obsidian-900 text-white px-5 py-4">
              <p className="text-[11px] font-mono uppercase tracking-widest text-coral-400">
                Resumen de orden
              </p>
              <h3 className="font-display font-bold text-lg mt-0.5">{order.event_title}</h3>
              <p className="text-xs text-slate-300 mt-1">{formatDateTimePE(order.event_start_at)}</p>
            </div>

            <div className="p-5 space-y-3 text-sm">
              <div className="flex justify-between">
                <span className="text-slate-500">Recinto</span>
                <span className="font-medium text-slate-900 text-right">{order.venue}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Zona</span>
                <span className="font-bold text-slate-900">{order.zone_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Cantidad</span>
                <span className="font-mono font-bold text-slate-900">
                  {order.quantity} × {formatCurrency(order.unit_price)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Asistente</span>
                <span className="font-medium text-slate-900 text-right">{order.attendee_name}</span>
              </div>
            </div>

            <div className="ticket-perforation px-5">
              <div className="border-t-2 border-dashed border-stone-200" />
            </div>

            <div className="p-5 space-y-2 text-sm bg-stone-50/70">
              <div className="flex justify-between">
                <span className="text-slate-500">Subtotal</span>
                <span className="tabular-price font-semibold">{formatCurrency(subtotal)}</span>
              </div>
              {discount > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <span>Descuento {appliedCoupon?.code ? `(${appliedCoupon.code})` : ''}</span>
                  <span className="tabular-price font-semibold">-{formatCurrency(discount)}</span>
                </div>
              )}
              <div className="flex justify-between items-baseline pt-2 border-t border-stone-200">
                <span className="font-display font-bold text-base text-slate-900">Total a pagar</span>
                <span className="tabular-price font-display font-bold text-2xl text-coral-600">
                  {formatCurrency(finalAmount)}
                </span>
              </div>
            </div>
          </aside>
        </div>
      )}

      {/* Confirm Cancel Modal */}
      <ConfirmReasonModal
        open={cancelModalOpen}
        onClose={() => setCancelModalOpen(false)}
        onConfirm={handleCancelOrder}
        title="¿Cancelar reserva temporal?"
        description="Al cancelar esta orden, tus cupos reservados volverán a estar disponibles inmediatamente para otros compradores."
        confirmLabel="Sí, cancelar reserva"
        requireReason={false}
        loading={cancelling}
        danger
      />

      {/* Full-Screen High-Contrast QR Modal */}
      <Modal
        open={Boolean(qrModal)}
        onClose={() => setQrModal(null)}
        title={qrModal?.ticket?.event_title || 'Código QR de acceso'}
        subtitle={`${qrModal?.ticket?.zone_name || ''} • ${qrModal?.ticket?.attendee_name || ''}`}
        maxWidth="max-w-sm"
      >
        {qrModal && (
          <div className="text-center space-y-4">
            <div className="p-4 rounded-2xl bg-white border-2 border-obsidian-900 inline-block">
              {qrModal.qrUrl ? (
                <img
                  src={qrModal.qrUrl}
                  alt={qrModal.ticket.ticket_code}
                  className="w-60 h-60 object-contain mx-auto"
                />
              ) : (
                <QrCode className="w-40 h-40 text-slate-400 mx-auto" />
              )}
            </div>
            <div>
              <p className="text-xs uppercase tracking-wider text-slate-500 font-semibold">
                Presenta este código en puerta
              </p>
              <p className="font-mono text-lg font-bold text-obsidian-900 tracking-wider mt-1 select-all">
                {qrModal.ticket.ticket_code}
              </p>
            </div>
            <StatusBadge status={qrModal.ticket.status} />
          </div>
        )}
      </Modal>
    </div>
  );
}
