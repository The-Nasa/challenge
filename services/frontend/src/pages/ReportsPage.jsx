import { useCallback, useEffect, useState } from 'react';
import { FileSpreadsheet, FileText, Filter } from 'lucide-react';
import { paymentsApi } from '../api/paymentsApi';
import { eventsApi } from '../api/eventsApi';
import { useToast } from '../context/ToastContext';
import { PAYMENT_METHODS, getPaymentMethodLabel } from '../utils/constants';
import { formatCurrency, formatDateTimePE } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import { SkeletonTable } from '../components/Skeleton';

const REPORT_TYPES = [
  { value: 'sales', label: 'Ventas Confirmadas' },
  { value: 'attendance', label: 'Asistentes y Check-In' },
  { value: 'refunds', label: 'Reembolsos' },
];

export default function ReportsPage() {
  const toast = useToast();
  const [events, setEvents] = useState([]);
  const [reportType, setReportType] = useState('sales');
  const [eventId, setEventId] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('');

  const [reportData, setReportData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState('');

  const buildFilters = useCallback(
    () => ({
      report_type: reportType,
      event_id: eventId || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      payment_method: reportType === 'attendance' ? undefined : paymentMethod || undefined,
    }),
    [reportType, eventId, dateFrom, dateTo, paymentMethod]
  );

  const loadReport = useCallback(async () => {
    setLoading(true);
    try {
      const data = await paymentsApi.getSalesReport(buildFilters());
      setReportData(data);
    } catch (err) {
      toast.error(err.detail || 'No se pudo cargar la vista previa del reporte.');
    } finally {
      setLoading(false);
    }
  }, [buildFilters, toast]);

  useEffect(() => {
    eventsApi
      .listEvents()
      .then((d) => setEvents(Array.isArray(d) ? d : []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handleExport = async (format) => {
    setExporting(format);
    try {
      const filters = buildFilters();
      if (format === 'excel') {
        await paymentsApi.exportReportExcel(filters);
        toast.success('Reporte Excel (.xlsx) descargado');
      } else {
        await paymentsApi.exportReportPdf(filters);
        toast.success('Reporte PDF descargado');
      }
    } catch (err) {
      toast.error(err.detail || 'No se pudo exportar el reporte.');
    } finally {
      setExporting('');
    }
  };

  const rows = Array.isArray(reportData)
    ? reportData
    : reportData?.rows || reportData?.items || [];
  const summary = !Array.isArray(reportData) ? reportData?.summary || reportData : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
            Exportación Operativa
          </p>
          <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">
            Reportes Excel y PDF
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Filtra por tipo de reporte, evento, fechas y método de pago antes de exportar.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => handleExport('excel')}
            disabled={Boolean(exporting)}
            className="inline-flex items-center gap-2 min-h-[46px] px-4 rounded-xl font-bold text-sm bg-emerald-700 hover:bg-emerald-800 text-white transition-colors disabled:opacity-50"
          >
            <FileSpreadsheet className="w-4 h-4" />
            <span>{exporting === 'excel' ? 'Generando...' : 'Exportar Excel (.xlsx)'}</span>
          </button>
          <button
            type="button"
            onClick={() => handleExport('pdf')}
            disabled={Boolean(exporting)}
            className="tw-btn-dark"
          >
            <FileText className="w-4 h-4" />
            <span>{exporting === 'pdf' ? 'Generando...' : 'Exportar PDF'}</span>
          </button>
        </div>
      </div>

      {/* Filters Panel */}
      <div className="tw-card p-5 space-y-4">
        <div className="flex flex-wrap gap-2">
          {REPORT_TYPES.map((rt) => (
            <button
              key={rt.value}
              type="button"
              onClick={() => setReportType(rt.value)}
              className={`px-4 py-2 rounded-xl text-sm font-bold min-h-[42px] transition-all ${
                reportType === rt.value
                  ? 'bg-obsidian-900 text-white shadow-sm'
                  : 'bg-stone-100 text-slate-600 hover:bg-stone-200'
              }`}
            >
              {rt.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label className="tw-label">Evento</label>
            <select value={eventId} onChange={(e) => setEventId(e.target.value)} className="tw-input">
              <option value="">Todos los eventos</option>
              {events.map((ev) => (
                <option key={ev.id} value={ev.id}>
                  {ev.title}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="tw-label">Desde</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="tw-input"
            />
          </div>
          <div>
            <label className="tw-label">Hasta</label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="tw-input"
            />
          </div>
          {reportType !== 'attendance' && (
            <div>
              <label className="tw-label">Método de pago</label>
              <select
                value={paymentMethod}
                onChange={(e) => setPaymentMethod(e.target.value)}
                className="tw-input"
              >
                <option value="">Todos</option>
                {PAYMENT_METHODS.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
      </div>

      {/* Summary Strip */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
          <div className="tw-card p-4">
            <p className="text-xs text-slate-500 font-semibold">Registros encontrados</p>
            <p className="font-display font-bold text-2xl mt-1">{rows.length}</p>
          </div>
          {summary.total_amount !== undefined && (
            <div className="tw-card p-4">
              <p className="text-xs text-slate-500 font-semibold">Monto total</p>
              <p className="tabular-price font-display font-bold text-2xl text-coral-600 mt-1">
                {formatCurrency(summary.total_amount)}
              </p>
            </div>
          )}
          {summary.total_tickets !== undefined && (
            <div className="tw-card p-4">
              <p className="text-xs text-slate-500 font-semibold">Total entradas</p>
              <p className="font-display font-bold text-2xl mt-1">{summary.total_tickets}</p>
            </div>
          )}
        </div>
      )}

      {/* Preview Table */}
      {loading ? (
        <SkeletonTable rows={5} />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={Filter}
          title="Sin datos para los filtros seleccionados"
          description="Modifica el rango de fechas o selecciona otro evento para ver resultados."
        />
      ) : (
        <div className="tw-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-stone-50 border-b border-stone-200 text-xs uppercase tracking-wider text-slate-500">
                {reportType === 'attendance' ? (
                  <tr>
                    <th className="px-4 py-3">Código Ticket</th>
                    <th className="px-4 py-3">Evento / Zona</th>
                    <th className="px-4 py-3">Asistente / DNI</th>
                    <th className="px-4 py-3">Estado</th>
                    <th className="px-4 py-3">Fecha Check-In</th>
                  </tr>
                ) : (
                  <tr>
                    <th className="px-4 py-3">Boleta / Orden</th>
                    <th className="px-4 py-3">Fecha</th>
                    <th className="px-4 py-3">Evento / Zona</th>
                    <th className="px-4 py-3">Comprador</th>
                    <th className="px-4 py-3">Método</th>
                    <th className="px-4 py-3 text-right">Monto</th>
                    <th className="px-4 py-3">Estado</th>
                  </tr>
                )}
              </thead>
              <tbody className="divide-y divide-stone-100">
                {rows.map((r, idx) =>
                  reportType === 'attendance' ? (
                    <tr key={r.id || idx} className="hover:bg-stone-50/70">
                      <td className="px-4 py-3 font-mono font-bold text-xs">{r.ticket_code}</td>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-slate-900">{r.event_title}</p>
                        <p className="text-xs text-slate-500">{r.zone_name}</p>
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-medium text-slate-900">{r.attendee_name}</p>
                        <p className="font-mono text-xs text-slate-500">{r.attendee_dni || '—'}</p>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={r.status} />
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-600">
                        {r.checked_in_at ? formatDateTimePE(r.checked_in_at, true) : 'Pendiente'}
                      </td>
                    </tr>
                  ) : (
                    <tr key={r.id || idx} className="hover:bg-stone-50/70">
                      <td className="px-4 py-3 font-mono text-xs font-bold">
                        {r.receipt_number || r.order_code}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600 whitespace-nowrap">
                        {formatDateTimePE(r.paid_at || r.refunded_at || r.created_at)}
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-slate-900">{r.event_title}</p>
                        <p className="text-xs text-slate-500">
                          {r.zone_name} {r.quantity ? `× ${r.quantity}` : ''}
                        </p>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <p className="font-semibold text-slate-900">{r.buyer_name}</p>
                        <p className="text-slate-500">{r.buyer_email}</p>
                      </td>
                      <td className="px-4 py-3 text-xs font-semibold">
                        {getPaymentMethodLabel(r.payment_method)}
                      </td>
                      <td className="px-4 py-3 text-right tabular-price font-bold">
                        {formatCurrency(r.amount)}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={r.status || (reportType === 'refunds' ? 'reembolsado' : 'confirmado')} />
                      </td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
