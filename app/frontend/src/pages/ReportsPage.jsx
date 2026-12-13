import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CreditCard,
  FileSpreadsheet,
  FileText,
  Truck,
} from 'lucide-react';
import { api } from '../api/client';
import {
  PAYMENT_METHOD_LABELS,
  firstDayOfMonthLimaISO,
  formatCurrency,
  formatDate,
  formatTime,
  todayLimaISO,
} from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../components/Toast';

export default function ReportsPage() {
  const toast = useToast();
  const [tab, setTab] = useState('payments'); // payments | debts | deliveries
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState('');

  // Payments report
  const [payFilters, setPayFilters] = useState({
    date_from: firstDayOfMonthLimaISO(),
    date_to: todayLimaISO(),
    method: '',
    include_voided: false,
  });
  const [payReport, setPayReport] = useState(null);

  // Debts report
  const [debtsReport, setDebtsReport] = useState(null);

  // Deliveries report
  const [delivFilters, setDelivFilters] = useState({
    date_from: firstDayOfMonthLimaISO(),
    date_to: todayLimaISO(),
    status: '',
    zone: '',
  });
  const [delivReport, setDelivReport] = useState(null);

  const loadReport = useCallback(async () => {
    setLoading(true);
    try {
      if (tab === 'payments') {
        const res = await api.get('/api/v1/reports/payments', {
          date_from: payFilters.date_from || undefined,
          date_to: payFilters.date_to || undefined,
          method: payFilters.method || undefined,
          include_voided: payFilters.include_voided,
          export: 'json',
        });
        setPayReport(res);
      } else if (tab === 'debts') {
        const res = await api.get('/api/v1/reports/debts', { export: 'json' });
        setDebtsReport(res);
      } else {
        const res = await api.get('/api/v1/reports/deliveries', {
          date_from: delivFilters.date_from || undefined,
          date_to: delivFilters.date_to || undefined,
          status: delivFilters.status || undefined,
          zone: delivFilters.zone || undefined,
          export: 'json',
        });
        setDelivReport(res);
      }
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar el reporte.');
    } finally {
      setLoading(false);
    }
  }, [tab, payFilters, delivFilters, toast]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handleExport = async (format) => {
    const key = `${tab}-${format}`;
    setExporting(key);
    try {
      if (tab === 'payments') {
        await api.downloadFile('/api/v1/reports/payments', {
          params: {
            date_from: payFilters.date_from || undefined,
            date_to: payFilters.date_to || undefined,
            method: payFilters.method || undefined,
            include_voided: payFilters.include_voided,
            export: format,
          },
          fallbackFilename: `reporte-pagos.${format}`,
        });
      } else if (tab === 'debts') {
        await api.downloadFile('/api/v1/reports/debts', {
          params: { export: format },
          fallbackFilename: `reporte-deudas.${format}`,
        });
      } else {
        await api.downloadFile('/api/v1/reports/deliveries', {
          params: {
            date_from: delivFilters.date_from || undefined,
            date_to: delivFilters.date_to || undefined,
            status: delivFilters.status || undefined,
            zone: delivFilters.zone || undefined,
            export: format,
          },
          fallbackFilename: `reporte-entregas.${format}`,
        });
      }
      toast.success(`Reporte descargado en formato ${format.toUpperCase()}.`);
    } catch (err) {
      toast.error(err.message || `Error al exportar ${format.toUpperCase()}.`);
    } finally {
      setExporting('');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Reportes y Exportaciones
          </h1>
          <p className="text-sm text-slate-500">
            Descarga reportes en Excel (.xlsx) y PDF con montos en S/ y fechas dd/mm/yyyy
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={Boolean(exporting)}
            onClick={() => handleExport('xlsx')}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-bold text-white shadow-sm transition hover:bg-emerald-700 disabled:opacity-50"
          >
            <FileSpreadsheet className="h-4 w-4" />
            {exporting === `${tab}-xlsx` ? 'Generando...' : 'Descargar Excel (.xlsx)'}
          </button>
          <button
            type="button"
            disabled={Boolean(exporting)}
            onClick={() => handleExport('pdf')}
            className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2.5 text-xs font-bold text-white shadow-sm transition hover:bg-rose-700 disabled:opacity-50"
          >
            <FileText className="h-4 w-4" />
            {exporting === `${tab}-pdf` ? 'Generando...' : 'Descargar PDF'}
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
        <button
          type="button"
          onClick={() => setTab('payments')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            tab === 'payments' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <CreditCard className="h-4 w-4" />
          Pagos
        </button>
        <button
          type="button"
          onClick={() => setTab('debts')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            tab === 'debts' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <AlertTriangle className="h-4 w-4" />
          Deudas pendientes
        </button>
        <button
          type="button"
          onClick={() => setTab('deliveries')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            tab === 'deliveries' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <Truck className="h-4 w-4" />
          Entregas
        </button>
      </div>

      {/* TAB 1: PAYMENTS (RF-45) */}
      {tab === 'payments' && (
        <div className="space-y-4">
          <div className="card p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="label-field">Desde</label>
                <input
                  type="date"
                  value={payFilters.date_from}
                  onChange={(e) => setPayFilters((f) => ({ ...f, date_from: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Hasta</label>
                <input
                  type="date"
                  value={payFilters.date_to}
                  onChange={(e) => setPayFilters((f) => ({ ...f, date_to: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Método de pago</label>
                <select
                  value={payFilters.method}
                  onChange={(e) => setPayFilters((f) => ({ ...f, method: e.target.value }))}
                  className="input-field"
                >
                  <option value="">Todos los métodos</option>
                  {['efectivo', 'yape', 'plin', 'transferencia'].map((m) => (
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
                    checked={payFilters.include_voided}
                    onChange={(e) =>
                      setPayFilters((f) => ({ ...f, include_voided: e.target.checked }))
                    }
                    className="rounded text-brand-600"
                  />
                  Incluir anulados
                </label>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="card p-4">
              <p className="text-xs font-semibold text-slate-500">Total recaudado</p>
              <p className="mt-1 text-2xl font-extrabold text-emerald-700">
                {formatCurrency(payReport?.total_amount)}
              </p>
            </div>
            <div className="card p-4">
              <p className="text-xs font-semibold text-slate-500">Cantidad de pagos</p>
              <p className="mt-1 text-2xl font-extrabold text-slate-900">
                {payReport?.count ?? 0}
              </p>
            </div>
            <div className="card p-4">
              <p className="text-xs font-semibold text-slate-500">Por método</p>
              <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs">
                {payReport?.by_method && Object.keys(payReport.by_method).length > 0 ? (
                  Object.entries(payReport.by_method).map(([m, val]) => (
                    <span key={m} className="font-semibold text-slate-700">
                      {PAYMENT_METHOD_LABELS[m] || m}: {formatCurrency(val)}
                    </span>
                  ))
                ) : (
                  <span className="text-slate-400">Sin datos</span>
                )}
              </div>
            </div>
          </div>

          <div className="card overflow-hidden">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">Cargando reporte...</div>
            ) : (payReport?.items || []).length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">
                No hay pagos en el rango seleccionado.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Recibo</th>
                      <th className="px-4 py-3">Fecha</th>
                      <th className="px-4 py-3">Cliente</th>
                      <th className="px-4 py-3">Método</th>
                      <th className="px-4 py-3">N° Op.</th>
                      <th className="px-4 py-3 text-right">Monto</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {payReport.items.map((p, idx) => (
                      <tr key={p.id || idx}>
                        <td className="px-4 py-3 font-mono text-xs font-bold">
                          {p.receipt_number}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-xs">
                          {formatDate(p.payment_date)}
                        </td>
                        <td className="px-4 py-3 font-semibold text-slate-800">{p.client_name}</td>
                        <td className="px-4 py-3 text-xs">
                          {PAYMENT_METHOD_LABELS[p.method] || p.method}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {p.operation_number || '—'}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-right font-bold">
                          {formatCurrency(p.amount)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: DEBTS (RF-46) */}
      {tab === 'debts' && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="card p-4">
              <p className="text-xs font-semibold text-slate-500">Total deuda pendiente</p>
              <p className="mt-1 text-2xl font-extrabold text-rose-700">
                {formatCurrency(debtsReport?.total_debt)}
              </p>
            </div>
            <div className="card p-4">
              <p className="text-xs font-semibold text-slate-500">Clientes con deuda / vencidos</p>
              <p className="mt-1 text-2xl font-extrabold text-slate-900">
                {debtsReport?.count ?? 0}
              </p>
            </div>
          </div>

          <div className="card overflow-hidden">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">Cargando deudas...</div>
            ) : (debtsReport?.items || []).length === 0 ? (
              <div className="p-8 text-center text-sm text-emerald-700 font-semibold">
                No existen deudas pendientes.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Cliente</th>
                      <th className="px-4 py-3">DNI / Celular</th>
                      <th className="px-4 py-3">Plan</th>
                      <th className="px-4 py-3">Estado</th>
                      <th className="px-4 py-3">Atraso</th>
                      <th className="px-4 py-3 text-right">Saldo pendiente</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {debtsReport.items.map((d, idx) => (
                      <tr key={d.subscription_id || idx}>
                        <td className="px-4 py-3 font-bold text-slate-900">
                          {d.full_name || d.client_name}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                          {d.dni} • {d.phone}
                        </td>
                        <td className="px-4 py-3 text-xs">{d.plan_name}</td>
                        <td className="px-4 py-3">
                          <StatusBadge status={d.subscription_status || d.status} size="xs" />
                        </td>
                        <td className="px-4 py-3 text-xs font-bold text-rose-700">
                          {d.days_overdue ?? 0} día(s)
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-right font-extrabold text-rose-700">
                          {formatCurrency(d.pending_balance)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: DELIVERIES (RF-47) */}
      {tab === 'deliveries' && (
        <div className="space-y-4">
          <div className="card p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="label-field">Desde</label>
                <input
                  type="date"
                  value={delivFilters.date_from}
                  onChange={(e) => setDelivFilters((f) => ({ ...f, date_from: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Hasta</label>
                <input
                  type="date"
                  value={delivFilters.date_to}
                  onChange={(e) => setDelivFilters((f) => ({ ...f, date_to: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Estado</label>
                <select
                  value={delivFilters.status}
                  onChange={(e) => setDelivFilters((f) => ({ ...f, status: e.target.value }))}
                  className="input-field"
                >
                  <option value="">Todos</option>
                  <option value="entregada">Entregada</option>
                  <option value="no_entregada">No entregada</option>
                  <option value="reprogramada">Reprogramada</option>
                  <option value="pendiente">Pendiente</option>
                </select>
              </div>
              <div>
                <label className="label-field">Zona</label>
                <input
                  type="text"
                  value={delivFilters.zone}
                  onChange={(e) => setDelivFilters((f) => ({ ...f, zone: e.target.value }))}
                  placeholder="Ej. Miraflores"
                  className="input-field"
                />
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[
              { k: 'total', label: 'Total', cls: 'text-slate-900' },
              { k: 'entregada', label: 'Entregadas', cls: 'text-emerald-700' },
              { k: 'pendiente', label: 'Pendientes', cls: 'text-amber-700' },
              { k: 'no_entregada', label: 'No entregadas', cls: 'text-rose-700' },
              { k: 'reprogramada', label: 'Reprogramadas', cls: 'text-sky-700' },
            ].map((s) => (
              <div key={s.k} className="card p-3.5 text-center">
                <p className="text-xs font-semibold text-slate-500">{s.label}</p>
                <p className={`mt-1 text-2xl font-extrabold ${s.cls}`}>
                  {delivReport?.summary?.[s.k] ?? 0}
                </p>
              </div>
            ))}
          </div>

          <div className="card overflow-hidden">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">Cargando entregas...</div>
            ) : (delivReport?.items || []).length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">
                No hay entregas en el periodo seleccionado.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Fecha</th>
                      <th className="px-4 py-3">Cliente</th>
                      <th className="px-4 py-3">Zona</th>
                      <th className="px-4 py-3">Estado</th>
                      <th className="px-4 py-3">Hora</th>
                      <th className="px-4 py-3">Observación / Motivo</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {delivReport.items.map((it, idx) => (
                      <tr key={it.id || idx}>
                        <td className="whitespace-nowrap px-4 py-3 font-semibold text-xs">
                          {formatDate(it.delivery_date)}
                        </td>
                        <td className="px-4 py-3 font-semibold text-slate-900">
                          {it.client_name}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {it.zone || it.zone_snapshot || 'General'}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={it.status} size="xs" />
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {it.delivered_at ? formatTime(it.delivered_at) : '—'}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {it.failure_reason || it.notes || '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
