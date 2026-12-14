import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Ticket,
  Receipt,
  Download,
  ArrowRight,
  QrCode,
  RefreshCw,
  Compass,
} from 'lucide-react';
import { ticketsApi } from '../api/ticketsApi';
import { paymentsApi } from '../api/paymentsApi';
import { useToast } from '../context/ToastContext';
import { formatCurrency, formatDateTimePE } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import TicketStubCard from '../components/TicketStubCard';
import Modal from '../components/Modal';
import EmptyState from '../components/EmptyState';
import { SkeletonCard } from '../components/Skeleton';

export default function MyTicketsPage() {
  const toast = useToast();
  const [tab, setTab] = useState('tickets'); // 'tickets' | 'orders'
  const [tickets, setTickets] = useState([]);
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [qrModal, setQrModal] = useState(null);
  const [downloadingReceiptId, setDownloadingReceiptId] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [myOrders, myTickets] = await Promise.all([
        ticketsApi.listMyOrders(),
        ticketsApi.listMyTickets(),
      ]);
      setOrders(Array.isArray(myOrders) ? myOrders : []);
      setTickets(Array.isArray(myTickets) ? myTickets : []);
    } catch (err) {
      toast.error(err.detail || 'No se pudieron cargar tus entradas.');
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleDownloadReceipt = async (order) => {
    if (!order.payment_id) return;
    setDownloadingReceiptId(order.id);
    try {
      await paymentsApi.downloadReceiptPdf(order.payment_id, order.order_code);
      toast.success('Boleta PDF descargada');
    } catch (err) {
      toast.error(err.detail || 'No se pudo descargar la boleta PDF.');
    } finally {
      setDownloadingReceiptId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
            Portal del Comprador
          </p>
          <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">Mis Entradas</h1>
          <p className="text-sm text-slate-500 mt-1">
            Accede a tus códigos QR para el ingreso en puerta, descarga tickets PDF y boletas.
          </p>
        </div>

        <button type="button" onClick={loadData} className="tw-btn-secondary">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Actualizar
        </button>
      </div>

      {/* Tabs */}
      <div className="inline-flex p-1.5 rounded-2xl bg-stone-200/70 border border-stone-200 gap-1">
        <button
          type="button"
          onClick={() => setTab('tickets')}
          className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-bold transition-all min-h-[42px] ${
            tab === 'tickets'
              ? 'bg-obsidian-900 text-white shadow-sm'
              : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          <Ticket className="w-4 h-4" />
          <span>Mis Tickets QR ({tickets.length})</span>
        </button>
        <button
          type="button"
          onClick={() => setTab('orders')}
          className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-bold transition-all min-h-[42px] ${
            tab === 'orders'
              ? 'bg-obsidian-900 text-white shadow-sm'
              : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          <Receipt className="w-4 h-4" />
          <span>Mis Órdenes ({orders.length})</span>
        </button>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <SkeletonCard />
          <SkeletonCard />
        </div>
      ) : tab === 'tickets' ? (
        tickets.length === 0 ? (
          <EmptyState
            icon={Ticket}
            title="Aún no tienes entradas emitidas"
            description="Explora el catálogo de espectáculos y reserva tus localidades con emisión QR inmediata."
            action={
              <Link to="/" className="tw-btn-primary">
                <Compass className="w-4 h-4" />
                Explorar eventos
              </Link>
            }
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {tickets.map((t) => (
              <TicketStubCard
                key={t.id}
                ticket={t}
                onOpenQrModal={(ticket, qrUrl) => setQrModal({ ticket, qrUrl })}
              />
            ))}
          </div>
        )
      ) : orders.length === 0 ? (
        <EmptyState
          icon={Receipt}
          title="Todavía no registras órdenes"
          description="Tus reservas pendientes, pagadas o canceladas aparecerán aquí."
          action={
            <Link to="/" className="tw-btn-primary">
              Explorar catálogo
            </Link>
          }
        />
      ) : (
        <div className="space-y-4">
          {orders.map((ord) => (
            <div
              key={ord.id}
              className="tw-card p-5 flex flex-col md:flex-row md:items-center justify-between gap-4"
            >
              <div className="space-y-1.5 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold px-2.5 py-0.5 rounded-lg bg-stone-100 text-slate-800">
                    {ord.order_code}
                  </span>
                  <StatusBadge status={ord.status} />
                  <span className="text-xs text-slate-500">{formatDateTimePE(ord.created_at)}</span>
                </div>
                <h3 className="font-display font-bold text-lg text-slate-900 truncate">
                  {ord.event_title}
                </h3>
                <p className="text-xs text-slate-600">
                  Zona <strong>{ord.zone_name}</strong> • {ord.quantity}{' '}
                  {ord.quantity === 1 ? 'entrada' : 'entradas'} • {ord.venue}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3 shrink-0">
                <div className="text-left md:text-right mr-2">
                  <p className="text-[11px] uppercase font-semibold text-slate-400">Total</p>
                  <p className="tabular-price text-xl font-display font-bold text-slate-900">
                    {formatCurrency(ord.total_amount)}
                  </p>
                </div>

                {ord.status === 'pendiente_pago' && (
                  <Link to={`/checkout/${ord.id}`} className="tw-btn-primary text-sm">
                    <span>Completar pago</span>
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                )}

                {ord.status === 'pagada' && ord.payment_id && (
                  <button
                    type="button"
                    onClick={() => handleDownloadReceipt(ord)}
                    disabled={downloadingReceiptId === ord.id}
                    className="tw-btn-secondary text-xs"
                  >
                    <Download className="w-4 h-4" />
                    {downloadingReceiptId === ord.id ? 'Descargando...' : 'Boleta PDF'}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* High-Contrast Full QR Modal for Door Check-In */}
      <Modal
        open={Boolean(qrModal)}
        onClose={() => setQrModal(null)}
        title={qrModal?.ticket?.event_title || 'Código QR'}
        subtitle={`${qrModal?.ticket?.zone_name || ''} • ${qrModal?.ticket?.attendee_name || ''}`}
        maxWidth="max-w-sm"
      >
        {qrModal && (
          <div className="text-center space-y-4">
            <div className="p-4 rounded-2xl bg-white border-2 border-obsidian-900 inline-block shadow-sm">
              {qrModal.qrUrl ? (
                <img
                  src={qrModal.qrUrl}
                  alt={`QR ${qrModal.ticket.ticket_code}`}
                  className="w-64 h-64 object-contain mx-auto"
                />
              ) : (
                <QrCode className="w-44 h-44 text-slate-400 mx-auto" />
              )}
            </div>
            <div>
              <p className="text-xs uppercase font-semibold tracking-wider text-slate-400">
                Código verificable
              </p>
              <p className="font-mono text-lg font-bold text-obsidian-900 tracking-wider mt-0.5 select-all">
                {qrModal.ticket.ticket_code}
              </p>
            </div>
            <div className="flex justify-center">
              <StatusBadge status={qrModal.ticket.status} />
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
