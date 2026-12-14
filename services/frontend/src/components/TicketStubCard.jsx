import { useState } from 'react';
import { Calendar, MapPin, Download, Maximize2, QrCode, User, CheckCircle2 } from 'lucide-react';
import StatusBadge from './StatusBadge';
import { formatCurrency, formatDateTimePE } from '../utils/format';
import { useTicketQr } from '../hooks/useTicketQr';
import { ticketsApi } from '../api/ticketsApi';
import { useToast } from '../context/ToastContext';

/**
 * Tarjeta distintiva TicketWave estilo ticket perforado con QR autenticado y descarga PDF.
 */
export default function TicketStubCard({ ticket, onOpenQrModal }) {
  const { qrUrl, loading: qrLoading } = useTicketQr(ticket?.id, true);
  const [downloading, setDownloading] = useState(false);
  const toast = useToast();

  if (!ticket) return null;

  const isInvalid = ticket.status === 'reembolsado' || ticket.status === 'cancelado';
  const isUsed = ticket.status === 'usado';

  const handleDownloadPdf = async () => {
    setDownloading(true);
    try {
      await ticketsApi.downloadTicketPdf(ticket.id, ticket.ticket_code);
      toast.success('Ticket PDF descargado');
    } catch (err) {
      toast.error(err.detail || 'No se pudo descargar el PDF del ticket');
    } finally {
      setDownloading(false);
    }
  };

  return (
    <article className="bg-white rounded-2xl border border-stone-200/90 shadow-ticket overflow-hidden flex flex-col">
      {/* Top obsidian stage strip */}
      <div className="bg-obsidian-900 text-white px-5 py-4 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-mono uppercase tracking-widest text-coral-400">
            ENTRADA DIGITAL • {ticket.zone_name}
          </p>
          <h3 className="font-display font-bold text-lg leading-tight mt-0.5 truncate">
            {ticket.event_title}
          </h3>
        </div>
        <StatusBadge status={ticket.status} className="shrink-0" />
      </div>

      {/* Main details */}
      <div className="p-5 grid grid-cols-1 sm:grid-cols-[1fr_auto] gap-4 items-center">
        <div className="space-y-2.5 text-sm">
          {ticket.event_start_at && (
            <div className="flex items-center gap-2 text-slate-700">
              <Calendar className="w-4 h-4 text-coral-600 shrink-0" />
              <span className="font-medium">{formatDateTimePE(ticket.event_start_at)}</span>
            </div>
          )}
          {ticket.venue && (
            <div className="flex items-center gap-2 text-slate-600">
              <MapPin className="w-4 h-4 text-slate-400 shrink-0" />
              <span className="truncate">{ticket.venue}</span>
            </div>
          )}
          <div className="flex items-center gap-2 text-slate-700">
            <User className="w-4 h-4 text-slate-400 shrink-0" />
            <span className="truncate font-medium">
              {ticket.attendee_name}
              {ticket.attendee_dni ? (
                <span className="font-mono text-xs text-slate-500 ml-1.5">
                  DNI {ticket.attendee_dni}
                </span>
              ) : null}
            </span>
          </div>
          <div className="pt-1 flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="text-xs text-slate-500">Precio unitario:</span>
            <span className="tabular-price font-bold text-slate-900">
              {formatCurrency(ticket.unit_price)}
            </span>
          </div>
          {isUsed && ticket.checked_in_at && (
            <div className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-lg">
              <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
              <span>Ingresó el {formatDateTimePE(ticket.checked_in_at, true)}</span>
            </div>
          )}
        </div>

        {/* QR Thumbnail */}
        <button
          type="button"
          onClick={() => onOpenQrModal?.(ticket, qrUrl)}
          className={`relative group w-28 h-28 mx-auto sm:mx-0 rounded-xl border-2 p-1.5 bg-white flex items-center justify-center transition-all ${
            isInvalid
              ? 'border-rose-200 opacity-55'
              : 'border-stone-200 hover:border-coral-500 hover:shadow-md'
          }`}
          title="Ampliar código QR para puerta"
        >
          {qrLoading ? (
            <div className="w-full h-full bg-stone-100 rounded-lg animate-pulse" />
          ) : qrUrl ? (
            <img
              src={qrUrl}
              alt={`Código QR ${ticket.ticket_code}`}
              className="w-full h-full object-contain rounded"
            />
          ) : (
            <QrCode className="w-12 h-12 text-slate-400" />
          )}
          {!isInvalid && (
            <span className="absolute bottom-1 right-1 bg-obsidian-900/85 text-white p-1 rounded-md opacity-90 group-hover:bg-coral-600 transition-colors">
              <Maximize2 className="w-3 h-3" />
            </span>
          )}
        </button>
      </div>

      {/* Perforated tear line */}
      <div className="ticket-perforation px-5">
        <div className="border-t-2 border-dashed border-stone-200" />
      </div>

      {/* Stub Footer: Monospace code + Actions */}
      <div className="px-5 py-3.5 bg-stone-50/70 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[10px] uppercase tracking-wider font-semibold text-slate-400">
            Código único de acceso
          </p>
          <p className="font-mono text-sm font-bold text-slate-900 tracking-wider select-all">
            {ticket.ticket_code}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onOpenQrModal?.(ticket, qrUrl)}
            className="tw-btn-secondary min-h-[40px] px-3 py-1.5 text-xs"
          >
            <QrCode className="w-4 h-4" />
            Ver QR
          </button>
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={downloading}
            className="tw-btn-dark min-h-[40px] px-3.5 py-1.5 text-xs"
          >
            <Download className="w-4 h-4" />
            {downloading ? 'Descargando...' : 'PDF'}
          </button>
        </div>
      </div>
    </article>
  );
}
