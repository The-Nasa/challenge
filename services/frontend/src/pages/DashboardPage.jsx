import { useCallback, useEffect, useState } from 'react';
import {
  TrendingUp,
  Calendar,
  Ticket,
  Gauge,
  Sparkles,
  RotateCcw,
  RefreshCw,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { paymentsApi } from '../api/paymentsApi';
import { useToast } from '../context/ToastContext';
import { formatCurrency } from '../utils/format';
import { getPaymentMethodLabel } from '../utils/constants';
import { SkeletonKpiGrid } from '../components/Skeleton';

export default function DashboardPage() {
  const toast = useToast();
  const [kpis, setKpis] = useState(null);
  const [charts, setCharts] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    try {
      const [kpiData, chartData] = await Promise.all([
        paymentsApi.getDashboardKpis(),
        paymentsApi.getDashboardCharts(),
      ]);
      setKpis(kpiData);
      setCharts(chartData);
    } catch (err) {
      toast.error(err.detail || 'No se pudieron cargar las métricas del dashboard.');
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const monthlySeries = (charts?.monthly_last_6_months || []).map((m) => ({
    label: m.month_label || m.year_month || '—',
    net_revenue: Number(m.net_revenue ?? m.revenue ?? 0),
    tickets_sold: Number(m.tickets_sold ?? 0),
  }));

  const byEvent = (charts?.by_event || []).map((e) => ({
    title: e.event_title || e.title || `Evento #${e.event_id}`,
    net_revenue: Number(e.net_revenue ?? e.revenue ?? 0),
    tickets_sold: Number(e.tickets_sold ?? 0),
  }));

  const byMethod = (charts?.by_payment_method || []).map((m) => ({
    method: getPaymentMethodLabel(m.payment_method || m.method),
    net_revenue: Number(m.net_revenue ?? m.revenue ?? 0),
    count: Number(m.payments_count ?? m.count ?? m.tickets_sold ?? 0),
  }));

  const maxMethodRevenue = Math.max(1, ...byMethod.map((m) => m.net_revenue));

  const kpiCards = kpis
    ? [
        {
          label: 'Ingresos Netos Totales',
          value: formatCurrency(kpis.net_revenue_total),
          sub: 'Excluye pagos reembolsados',
          icon: TrendingUp,
          accent: 'bg-obsidian-900 text-coral-400',
        },
        {
          label: 'Ingresos del Mes',
          value: formatCurrency(kpis.net_revenue_month),
          sub: 'Mes calendario actual (Lima)',
          icon: Calendar,
          accent: 'bg-coral-50 text-coral-600',
        },
        {
          label: 'Entradas Vendidas',
          value: String(kpis.tickets_sold ?? 0),
          sub: 'Confirmadas activas',
          icon: Ticket,
          accent: 'bg-emerald-50 text-emerald-700',
        },
        {
          label: 'Tasa de Ocupación',
          value: `${Number(kpis.average_occupancy_pct ?? 0).toFixed(1)}%`,
          sub: 'Promedio sobre aforo total',
          icon: Gauge,
          accent: 'bg-amber-50 text-amber-700',
        },
        {
          label: 'Eventos Activos',
          value: String(kpis.active_events_count ?? 0),
          sub: 'Publicados / agotados',
          icon: Sparkles,
          accent: 'bg-stone-100 text-obsidian-900',
        },
        {
          label: 'Reembolsos',
          value: formatCurrency(kpis.refunds_total_amount),
          sub: `${kpis.refunds_count ?? 0} devoluciones registradas`,
          icon: RotateCcw,
          accent: 'bg-rose-50 text-rose-700',
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
            Analítica Ejecutiva
          </p>
          <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">
            Dashboard de Rendimiento
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Ingresos netos reales en Soles (PEN), ocupación y desempeño de los últimos 6 meses.
          </p>
        </div>

        <button type="button" onClick={loadDashboard} className="tw-btn-secondary">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Actualizar KPIs
        </button>
      </div>

      {loading ? (
        <SkeletonKpiGrid count={6} />
      ) : (
        <>
          {/* 6 Executive KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {kpiCards.map((card) => (
              <div key={card.label} className="tw-card p-5 flex items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    {card.label}
                  </p>
                  <p className="tabular-price text-2xl sm:text-3xl font-display font-bold text-slate-900 mt-2">
                    {card.value}
                  </p>
                  <p className="text-xs text-slate-500 mt-1">{card.sub}</p>
                </div>
                <div className={`w-11 h-11 rounded-2xl flex items-center justify-center shrink-0 ${card.accent}`}>
                  <card.icon className="w-5 h-5" />
                </div>
              </div>
            ))}
          </div>

          {/* 6-Month Revenue & Tickets Chart */}
          <div className="tw-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-display font-bold text-lg text-slate-900">
                  Evolución de los últimos 6 meses
                </h2>
                <p className="text-xs text-slate-500">
                  Ingresos netos mensuales en S/ (reembolsos excluidos)
                </p>
              </div>
              <span className="text-xs font-mono px-2.5 py-1 rounded-lg bg-stone-100 text-slate-600">
                {monthlySeries.length} periodos
              </span>
            </div>

            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthlySeries} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: '#475569', fontSize: 12 }} />
                  <YAxis
                    tick={{ fill: '#475569', fontSize: 12 }}
                    tickFormatter={(v) => `S/${v}`}
                  />
                  <Tooltip
                    formatter={(val, name) =>
                      name === 'net_revenue'
                        ? [formatCurrency(val), 'Ingresos netos']
                        : [val, 'Entradas vendidas']
                    }
                    contentStyle={{
                      borderRadius: '12px',
                      border: '1px solid #E7E5E4',
                      boxShadow: '0 10px 25px rgba(15,23,42,0.1)',
                    }}
                  />
                  <Bar
                    dataKey="net_revenue"
                    name="net_revenue"
                    fill="#EA580C"
                    radius={[8, 8, 0, 0]}
                    maxBarSize={48}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Side-by-side Comparisons */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* By Event */}
            <div className="tw-card p-6 space-y-4">
              <h2 className="font-display font-bold text-lg text-slate-900">
                Ingresos netos por evento
              </h2>
              {byEvent.length === 0 ? (
                <p className="text-sm text-slate-500">Aún no hay ventas confirmadas por evento.</p>
              ) : (
                <div className="space-y-3">
                  {byEvent.map((ev, i) => (
                    <div
                      key={i}
                      className="p-3.5 rounded-xl bg-stone-50 border border-stone-200/80 flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <p className="font-semibold text-sm text-slate-900 truncate">{ev.title}</p>
                        <p className="text-xs text-slate-500">{ev.tickets_sold} entradas vendidas</p>
                      </div>
                      <p className="tabular-price font-bold text-base text-obsidian-900 shrink-0">
                        {formatCurrency(ev.net_revenue)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* By Payment Method */}
            <div className="tw-card p-6 space-y-4">
              <h2 className="font-display font-bold text-lg text-slate-900">
                Distribución por método de pago
              </h2>
              {byMethod.length === 0 ? (
                <p className="text-sm text-slate-500">Sin pagos confirmados aún.</p>
              ) : (
                <div className="space-y-4">
                  {byMethod.map((m, i) => {
                    const widthPct = Math.round((m.net_revenue / maxMethodRevenue) * 100);
                    return (
                      <div key={i} className="space-y-1.5">
                        <div className="flex items-center justify-between text-sm">
                          <span className="font-semibold text-slate-800">
                            {m.method}{' '}
                            <span className="text-xs text-slate-400 font-normal">
                              ({m.count} ops)
                            </span>
                          </span>
                          <span className="tabular-price font-bold text-slate-900">
                            {formatCurrency(m.net_revenue)}
                          </span>
                        </div>
                        <div className="w-full h-2.5 rounded-full bg-stone-200 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-obsidian-900 transition-all duration-500"
                            style={{ width: `${Math.max(4, widthPct)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
