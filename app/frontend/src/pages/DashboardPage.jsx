import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Banknote,
  CalendarClock,
  CreditCard,
  MessageCircle,
  RefreshCw,
  Truck,
  UserPlus,
  Users,
  UtensilsCrossed,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { formatCurrency, formatDate } from '../utils/format';
import { useToast } from '../components/Toast';

export default function DashboardPage() {
  const toast = useToast();
  const [dashboard, setDashboard] = useState(null);
  const [notifications, setNotifications] = useState(null);
  const [loading, setLoading] = useState(true);
  const [chartType, setChartType] = useState('bar');
  const [alertTab, setAlertTab] = useState('expiring');

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [dash, notifs] = await Promise.all([
        api.get('/api/v1/dashboard'),
        api.get('/api/v1/notifications'),
      ]);
      setDashboard(dash);
      setNotifications(notifs);
      if ((notifs?.expired_count || 0) > 0 && (notifs?.expiring_count || 0) === 0) {
        setAlertTab('expired');
      }
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar el dashboard.');
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const todayDeliv = dashboard?.today_deliveries || {
    total: 0,
    pendiente: 0,
    entregada: 0,
    no_entregada: 0,
    reprogramada: 0,
  };
  const chartData = dashboard?.income_last_6_months || [];
  const expiringSoon = notifications?.expiring_soon || [];
  const expired = notifications?.expired || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Panel de Control
          </h1>
          <p className="text-sm text-slate-500">
            Resumen operativo, ingresos mensuales y alertas de vencimiento
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={loadData} className="btn-secondary py-2">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Actualizar
          </button>
          <Link to="/pagos" className="btn-primary py-2">
            <CreditCard className="h-4 w-4" />
            Registrar pago
          </Link>
        </div>
      </div>

      {/* 5 KPI Cards (RF-43) */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard
          title="Ingresos del mes"
          value={loading ? '...' : formatCurrency(dashboard?.monthly_income)}
          subtitle="Pagos válidos en caja"
          icon={Banknote}
          tone="emerald"
          to="/pagos"
        />
        <KpiCard
          title="Clientes activos"
          value={loading ? '...' : String(dashboard?.active_clients_count ?? 0)}
          subtitle="Con servicio habilitado"
          icon={Users}
          tone="brand"
          to="/clientes"
        />
        <KpiCard
          title="Por vencer (3 días)"
          value={loading ? '...' : String(dashboard?.expiring_subscriptions_count ?? 0)}
          subtitle="Listos para renovar"
          icon={CalendarClock}
          tone="amber"
          to="/suscripciones"
        />
        <KpiCard
          title="Clientes morosos"
          value={loading ? '...' : String(dashboard?.morosos_count ?? 0)}
          subtitle="Deuda o plan vencido"
          icon={AlertTriangle}
          tone="rose"
          to="/pagos?tab=morosos"
        />
        <KpiCard
          title="Entregas hoy"
          value={loading ? '...' : `${todayDeliv.entregada} / ${todayDeliv.total}`}
          subtitle={`${todayDeliv.pendiente} pend. • ${todayDeliv.no_entregada} no entr.`}
          icon={Truck}
          tone="sky"
          to="/entregas"
        />
      </div>

      {/* Quick Shortcuts */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <Link
          to="/entregas"
          className="card flex items-center gap-3 p-3.5 transition hover:border-brand-300 hover:bg-brand-50/30"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sky-50 text-sky-600">
            <Truck className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-bold text-slate-900">Ruta de hoy</p>
            <p className="truncate text-[11px] text-slate-500">
              {todayDeliv.pendiente} pendientes
            </p>
          </div>
        </Link>
        <Link
          to="/clientes"
          className="card flex items-center gap-3 p-3.5 transition hover:border-brand-300 hover:bg-brand-50/30"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
            <UserPlus className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-bold text-slate-900">Clientes</p>
            <p className="truncate text-[11px] text-slate-500">Gestionar padrón</p>
          </div>
        </Link>
        <Link
          to="/menu"
          className="card flex items-center gap-3 p-3.5 transition hover:border-brand-300 hover:bg-brand-50/30"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
            <UtensilsCrossed className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-bold text-slate-900">Menú semanal</p>
            <p className="truncate text-[11px] text-slate-500">Planificar y compartir</p>
          </div>
        </Link>
        <Link
          to="/reportes"
          className="card flex items-center gap-3 p-3.5 transition hover:border-brand-300 hover:bg-brand-50/30"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
            <Banknote className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-bold text-slate-900">Reportes</p>
            <p className="truncate text-[11px] text-slate-500">Exportar Excel / PDF</p>
          </div>
        </Link>
      </div>

      {/* Chart + Alerts Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* 6-Month Revenue Chart (RF-44) */}
        <section className="card p-5 lg:col-span-7">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Ingresos de los últimos 6 meses
              </h2>
              <p className="text-xs text-slate-500">
                Solo pagos reales vigentes (excluye pagos anulados y saldos internos)
              </p>
            </div>
            <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-0.5 text-xs font-semibold">
              <button
                type="button"
                onClick={() => setChartType('bar')}
                className={`rounded-lg px-2.5 py-1 transition ${
                  chartType === 'bar' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
                }`}
              >
                Barras
              </button>
              <button
                type="button"
                onClick={() => setChartType('area')}
                className={`rounded-lg px-2.5 py-1 transition ${
                  chartType === 'area' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
                }`}
              >
                Área
              </button>
            </div>
          </div>

          <div className="h-72 w-full">
            {loading ? (
              <div className="flex h-full items-center justify-center">
                <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                {chartType === 'bar' ? (
                  <BarChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 12, fill: '#64748b' }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 12, fill: '#64748b' }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `S/${v}`}
                    />
                    <Tooltip
                      formatter={(val) => [formatCurrency(val), 'Ingresos']}
                      contentStyle={{
                        borderRadius: '12px',
                        border: '1px solid #e2e8f0',
                        boxShadow: '0 10px 15px -3px rgba(0,0,0,0.08)',
                      }}
                    />
                    <Bar dataKey="total" fill="#ea580c" radius={[8, 8, 0, 0]} maxBarSize={48} />
                  </BarChart>
                ) : (
                  <AreaChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="incomeGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#ea580c" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#ea580c" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 12, fill: '#64748b' }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 12, fill: '#64748b' }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `S/${v}`}
                    />
                    <Tooltip
                      formatter={(val) => [formatCurrency(val), 'Ingresos']}
                      contentStyle={{
                        borderRadius: '12px',
                        border: '1px solid #e2e8f0',
                        boxShadow: '0 10px 15px -3px rgba(0,0,0,0.08)',
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="total"
                      stroke="#ea580c"
                      strokeWidth={2.5}
                      fill="url(#incomeGrad)"
                    />
                  </AreaChart>
                )}
              </ResponsiveContainer>
            )}
          </div>
        </section>

        {/* Alerts Panel (RF-40, RF-41, RF-42) */}
        <section className="card flex flex-col overflow-hidden lg:col-span-5">
          <div className="border-b border-slate-100 p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">Alertas y WhatsApp</h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-slate-700">
                {notifications?.total_alerts ?? 0} alertas
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setAlertTab('expiring')}
                className={`rounded-xl px-3 py-2 text-xs font-bold transition ${
                  alertTab === 'expiring'
                    ? 'bg-amber-50 text-amber-800 ring-1 ring-amber-200'
                    : 'bg-slate-50 text-slate-600 hover:bg-slate-100'
                }`}
              >
                Por vencer ({expiringSoon.length})
              </button>
              <button
                type="button"
                onClick={() => setAlertTab('expired')}
                className={`rounded-xl px-3 py-2 text-xs font-bold transition ${
                  alertTab === 'expired'
                    ? 'bg-rose-50 text-rose-800 ring-1 ring-rose-200'
                    : 'bg-slate-50 text-slate-600 hover:bg-slate-100'
                }`}
              >
                Vencidas ({expired.length})
              </button>
            </div>
          </div>

          <div className="max-h-80 flex-1 divide-y divide-slate-100 overflow-y-auto">
            {alertTab === 'expiring' ? (
              expiringSoon.length === 0 ? (
                <p className="p-8 text-center text-sm text-slate-500">
                  No hay suscripciones próximas a vencer en los siguientes 3 días.
                </p>
              ) : (
                expiringSoon.map((item) => (
                  <div
                    key={item.subscription_id}
                    className="flex items-center justify-between gap-3 p-4 hover:bg-slate-50/70"
                  >
                    <div className="min-w-0">
                      <Link
                        to={`/clientes/${item.client_id}`}
                        className="block truncate text-sm font-bold text-slate-900 hover:text-brand-600"
                      >
                        {item.client_name}
                      </Link>
                      <p className="truncate text-xs text-slate-500">{item.plan_name}</p>
                      <p className="mt-0.5 text-xs font-semibold text-amber-700">
                        Vence {formatDate(item.end_date)} ({item.days_remaining} día(s))
                      </p>
                    </div>
                    {item.whatsapp_renewal_url && (
                      <a
                        href={item.whatsapp_renewal_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn-whatsapp shrink-0 px-3 py-2 text-xs"
                      >
                        <MessageCircle className="h-4 w-4" />
                        Renovar
                      </a>
                    )}
                  </div>
                ))
              )
            ) : expired.length === 0 ? (
              <p className="p-8 text-center text-sm text-slate-500">
                ¡Excelente! No hay suscripciones vencidas pendientes.
              </p>
            ) : (
              expired.map((item) => (
                <div
                  key={item.subscription_id}
                  className="flex flex-col gap-2.5 p-4 hover:bg-slate-50/70 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <Link
                      to={`/clientes/${item.client_id}`}
                      className="block truncate text-sm font-bold text-slate-900 hover:text-brand-600"
                    >
                      {item.client_name}
                    </Link>
                    <p className="truncate text-xs text-slate-500">{item.plan_name}</p>
                    <p className="mt-0.5 text-xs font-semibold text-rose-700">
                      {item.days_overdue} día(s) atraso • Saldo: {formatCurrency(item.pending_balance)}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5">
                    {item.whatsapp_collection_url && (
                      <a
                        href={item.whatsapp_collection_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn-whatsapp px-2.5 py-1.5 text-xs"
                      >
                        <MessageCircle className="h-3.5 w-3.5" />
                        Cobrar
                      </a>
                    )}
                    {item.whatsapp_renewal_url && (
                      <a
                        href={item.whatsapp_renewal_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn-secondary px-2.5 py-1.5 text-xs"
                      >
                        Renovar
                      </a>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="border-t border-slate-100 bg-slate-50 px-4 py-2.5 text-right">
            <Link
              to="/pagos?tab=morosos"
              className="inline-flex items-center gap-1 text-xs font-bold text-brand-600 hover:underline"
            >
              Ver lista completa de morosos
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </section>
      </div>
    </div>
  );
}

function KpiCard({ title, value, subtitle, icon: Icon, tone, to }) {
  const tones = {
    emerald: 'bg-emerald-50 text-emerald-600',
    brand: 'bg-brand-50 text-brand-600',
    amber: 'bg-amber-50 text-amber-600',
    rose: 'bg-rose-50 text-rose-600',
    sky: 'bg-sky-50 text-sky-600',
  };
  return (
    <Link
      to={to}
      className="card group flex flex-col justify-between p-4 transition hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-semibold text-slate-500">{title}</span>
        <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${tones[tone]}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
      <div className="mt-3">
        <p className="text-2xl font-extrabold tracking-tight text-slate-900">{value}</p>
        <p className="mt-0.5 truncate text-xs text-slate-500">{subtitle}</p>
      </div>
    </Link>
  );
}
