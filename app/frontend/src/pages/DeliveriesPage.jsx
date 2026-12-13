import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Calendar,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  History,
  MapPin,
  MessageCircle,
  Phone,
  RefreshCw,
  RotateCcw,
  Save,
  Truck,
  XCircle,
  ArrowUpDown,
} from 'lucide-react';
import { api } from '../api/client';
import {
  NON_DELIVERY_POLICY_LABELS,
  buildWhatsappDirectUrl,
  formatCurrency,
  formatDate,
  formatTime,
  shiftDaysISO,
  todayLimaISO,
  firstDayOfMonthLimaISO,
} from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

const QUICK_FAILURE_REASONS = [
  'Cliente no se encontraba',
  'Dirección cerrada / sin respuesta',
  'Cliente avisó que no recibía hoy',
  'Dirección inaccesible',
];

export default function DeliveriesPage() {
  const toast = useToast();
  const [tab, setTab] = useState('daily'); // 'daily' | 'history'
  const [selectedDate, setSelectedDate] = useState(todayLimaISO());
  const [zoneFilter, setZoneFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dailyData, setDailyData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [defaultPolicy, setDefaultPolicy] = useState('reponer');
  const [updatingId, setUpdatingId] = useState(null);

  // Route reorder mode
  const [reorderMode, setReorderMode] = useState(false);
  const [reorderItems, setReorderItems] = useState([]);
  const [savingOrder, setSavingOrder] = useState(false);

  // Modals
  const [failModal, setFailModal] = useState(null);
  const [failReason, setFailReason] = useState('');
  const [failPolicy, setFailPolicy] = useState('reponer');
  const [failNotes, setFailNotes] = useState('');

  const [rescheduleModal, setRescheduleModal] = useState(null);
  const [rescheduleDate, setRescheduleDate] = useState('');
  const [rescheduleNotes, setRescheduleNotes] = useState('');

  // History tab state
  const [historyItems, setHistoryItems] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [clientsList, setClientsList] = useState([]);
  const [histFilters, setHistFilters] = useState({
    client_id: '',
    date_from: firstDayOfMonthLimaISO(),
    date_to: todayLimaISO(),
    status: '',
    zone: '',
  });

  useEffect(() => {
    api
      .get('/api/v1/business')
      .then((b) => {
        if (b?.default_non_delivery_policy) {
          setDefaultPolicy(b.default_non_delivery_policy);
        }
      })
      .catch(() => {});
  }, []);

  const loadDaily = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get('/api/v1/deliveries/daily', {
        date: selectedDate,
        zone: zoneFilter || undefined,
        status: statusFilter || undefined,
      });
      setDailyData(data);
      setReorderItems(
        (data?.items || []).map((it) => ({
          delivery_id: it.id,
          client_name: it.client_name,
          address: it.address,
          zone: it.zone || 'General',
          route_order: it.route_order ?? 0,
        }))
      );
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar la lista de entregas.');
    } finally {
      setLoading(false);
    }
  }, [selectedDate, zoneFilter, statusFilter, toast]);

  useEffect(() => {
    if (tab === 'daily') loadDaily();
  }, [tab, loadDaily]);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const data = await api.get('/api/v1/deliveries', {
        client_id: histFilters.client_id || undefined,
        date_from: histFilters.date_from || undefined,
        date_to: histFilters.date_to || undefined,
        status: histFilters.status || undefined,
        zone: histFilters.zone || undefined,
      });
      setHistoryItems(Array.isArray(data) ? data : data?.items || []);
    } catch (err) {
      toast.error(err.message || 'Error al cargar historial de entregas.');
    } finally {
      setHistoryLoading(false);
    }
  }, [histFilters, toast]);

  useEffect(() => {
    if (tab === 'history') {
      loadHistory();
      if (clientsList.length === 0) {
        api
          .get('/api/v1/clients')
          .then((list) => setClientsList(Array.isArray(list) ? list : []))
          .catch(() => {});
      }
    }
  }, [tab, loadHistory, clientsList.length]);

  const markDelivered = async (item) => {
    setUpdatingId(item.id);
    try {
      await api.patch(`/api/v1/deliveries/${item.id}`, { status: 'entregada' });
      toast.success(`Entrega de ${item.client_name} marcada como entregada.`);
      await loadDaily();
    } catch (err) {
      toast.error(err.message || 'No se pudo actualizar la entrega.');
    } finally {
      setUpdatingId(null);
    }
  };

  const openFailModal = (item) => {
    setFailModal(item);
    setFailReason(item.failure_reason || '');
    setFailPolicy(item.non_delivery_policy || defaultPolicy || 'reponer');
    setFailNotes(item.notes || '');
  };

  const submitFail = async (e) => {
    e.preventDefault();
    if (!failReason.trim()) {
      toast.warning('Debes indicar el motivo de la no entrega.');
      return;
    }
    setUpdatingId(failModal.id);
    try {
      const res = await api.patch(`/api/v1/deliveries/${failModal.id}`, {
        status: 'no_entregada',
        failure_reason: failReason.trim(),
        non_delivery_policy: failPolicy,
        notes: failNotes.trim(),
      });
      let msg = `Marcada como no entregada (${failModal.client_name}).`;
      if (res?.policy_effect?.new_end_date) {
        msg += ` Día repuesto: nuevo fin ${formatDate(res.policy_effect.new_end_date)}.`;
      } else if (res?.policy_effect?.credit_added) {
        msg += ` Acreditado ${formatCurrency(res.policy_effect.credit_added)} a saldo a favor.`;
      }
      toast.success(msg);
      setFailModal(null);
      await loadDaily();
    } catch (err) {
      toast.error(err.message || 'No se pudo registrar la no entrega.');
    } finally {
      setUpdatingId(null);
    }
  };

  const openRescheduleModal = (item) => {
    setRescheduleModal(item);
    setRescheduleDate(item.rescheduled_to_date || shiftDaysISO(selectedDate, 1));
    setRescheduleNotes(item.notes || '');
  };

  const submitReschedule = async (e) => {
    e.preventDefault();
    setUpdatingId(rescheduleModal.id);
    try {
      await api.patch(`/api/v1/deliveries/${rescheduleModal.id}`, {
        status: 'reprogramada',
        rescheduled_to_date: rescheduleDate || undefined,
        notes: rescheduleNotes.trim(),
      });
      toast.success(
        `Entrega de ${rescheduleModal.client_name} reprogramada para ${formatDate(rescheduleDate)}.`
      );
      setRescheduleModal(null);
      await loadDaily();
    } catch (err) {
      toast.error(err.message || 'No se pudo reprogramar la entrega.');
    } finally {
      setUpdatingId(null);
    }
  };

  const moveOrder = (idx, dir) => {
    const next = [...reorderItems];
    const target = idx + dir;
    if (target < 0 || target >= next.length) return;
    [next[idx], next[target]] = [next[target], next[idx]];
    setReorderItems(next.map((it, i) => ({ ...it, route_order: i + 1 })));
  };

  const saveReorder = async () => {
    setSavingOrder(true);
    try {
      await api.patch('/api/v1/deliveries/reorder', {
        items: reorderItems.map((it, idx) => ({
          delivery_id: it.delivery_id,
          zone: it.zone || 'General',
          route_order: Number(it.route_order) || idx + 1,
        })),
      });
      toast.success('Orden de ruta actualizado.');
      setReorderMode(false);
      await loadDaily();
    } catch (err) {
      toast.error(err.message || 'No se pudo guardar el orden.');
    } finally {
      setSavingOrder(false);
    }
  };

  const summary = dailyData?.summary || {
    total: 0,
    pendiente: 0,
    entregada: 0,
    no_entregada: 0,
    reprogramada: 0,
  };
  const progressPct =
    summary.total > 0 ? Math.round((summary.entregada / summary.total) * 100) : 0;
  const items = dailyData?.items || [];
  const zones = dailyData?.zones || [];

  return (
    <div className="space-y-5">
      {/* Header + Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Control de Entregas
          </h1>
          <p className="text-sm text-slate-500">
            Lista automática diaria ordenada por zona y ruta (excluye morosos y suspendidos)
          </p>
        </div>
        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
          <button
            type="button"
            onClick={() => setTab('daily')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold transition ${
              tab === 'daily' ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-600 hover:bg-slate-50'
            }`}
          >
            <Truck className="h-4 w-4" />
            Ruta del día
          </button>
          <button
            type="button"
            onClick={() => setTab('history')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold transition ${
              tab === 'history'
                ? 'bg-brand-600 text-white shadow-sm'
                : 'text-slate-600 hover:bg-slate-50'
            }`}
          >
            <History className="h-4 w-4" />
            Historial
          </button>
        </div>
      </div>

      {tab === 'daily' ? (
        <>
          {/* Date Controls & Summary Bar */}
          <div className="card space-y-4 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setSelectedDate((d) => shiftDaysISO(d, -1))}
                  className="btn-secondary px-2.5 py-2"
                  aria-label="Día anterior"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <div className="relative">
                  <input
                    type="date"
                    value={selectedDate}
                    onChange={(e) => e.target.value && setSelectedDate(e.target.value)}
                    className="input-field py-2 text-sm font-semibold"
                  />
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedDate((d) => shiftDaysISO(d, 1))}
                  className="btn-secondary px-2.5 py-2"
                  aria-label="Día siguiente"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedDate(todayLimaISO())}
                  className="btn-secondary px-3 py-2 text-xs"
                >
                  Hoy
                </button>
              </div>

              <div className="flex items-center gap-2">
                {items.length > 1 && (
                  <button
                    type="button"
                    onClick={() => setReorderMode((v) => !v)}
                    className={`btn-secondary py-2 text-xs ${
                      reorderMode ? 'border-brand-400 bg-brand-50 text-brand-700' : ''
                    }`}
                  >
                    <ArrowUpDown className="h-4 w-4" />
                    {reorderMode ? 'Cancelar orden' : 'Ordenar ruta'}
                  </button>
                )}
                <button type="button" onClick={loadDaily} className="btn-secondary py-2 text-xs">
                  <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
                </button>
              </div>
            </div>

            {/* Progress + Counters */}
            <div>
              <div className="mb-1.5 flex items-center justify-between text-xs font-semibold">
                <span className="text-slate-600">
                  Avance del {dailyData?.date_formatted || formatDate(selectedDate)}
                </span>
                <span className="text-emerald-700">
                  {summary.entregada} de {summary.total} entregadas ({progressPct}%)
                </span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-emerald-500 transition-all duration-300"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
              <div className="mt-3 grid grid-cols-4 gap-2 text-center">
                <button
                  type="button"
                  onClick={() => setStatusFilter((s) => (s === 'pendiente' ? '' : 'pendiente'))}
                  className={`rounded-xl border px-2 py-2 transition ${
                    statusFilter === 'pendiente'
                      ? 'border-amber-400 bg-amber-50'
                      : 'border-slate-100 bg-slate-50'
                  }`}
                >
                  <p className="text-base font-extrabold text-amber-700">{summary.pendiente}</p>
                  <p className="text-[11px] font-semibold text-slate-600">Pend.</p>
                </button>
                <button
                  type="button"
                  onClick={() => setStatusFilter((s) => (s === 'entregada' ? '' : 'entregada'))}
                  className={`rounded-xl border px-2 py-2 transition ${
                    statusFilter === 'entregada'
                      ? 'border-emerald-400 bg-emerald-50'
                      : 'border-slate-100 bg-slate-50'
                  }`}
                >
                  <p className="text-base font-extrabold text-emerald-700">{summary.entregada}</p>
                  <p className="text-[11px] font-semibold text-slate-600">Entreg.</p>
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setStatusFilter((s) => (s === 'no_entregada' ? '' : 'no_entregada'))
                  }
                  className={`rounded-xl border px-2 py-2 transition ${
                    statusFilter === 'no_entregada'
                      ? 'border-rose-400 bg-rose-50'
                      : 'border-slate-100 bg-slate-50'
                  }`}
                >
                  <p className="text-base font-extrabold text-rose-700">{summary.no_entregada}</p>
                  <p className="text-[11px] font-semibold text-slate-600">No entr.</p>
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setStatusFilter((s) => (s === 'reprogramada' ? '' : 'reprogramada'))
                  }
                  className={`rounded-xl border px-2 py-2 transition ${
                    statusFilter === 'reprogramada'
                      ? 'border-sky-400 bg-sky-50'
                      : 'border-slate-100 bg-slate-50'
                  }`}
                >
                  <p className="text-base font-extrabold text-sky-700">{summary.reprogramada}</p>
                  <p className="text-[11px] font-semibold text-slate-600">Reprog.</p>
                </button>
              </div>
            </div>

            {/* Zone Filter Pills */}
            {zones.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                <span className="mr-1 text-xs font-semibold text-slate-500">Zona:</span>
                <button
                  type="button"
                  onClick={() => setZoneFilter('')}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    zoneFilter === ''
                      ? 'bg-slate-900 text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  Todas
                </button>
                {zones.map((z) => (
                  <button
                    key={z}
                    type="button"
                    onClick={() => setZoneFilter(z)}
                    className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                      zoneFilter === z
                        ? 'bg-brand-600 text-white'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    {z}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Reorder Mode Panel */}
          {reorderMode ? (
            <div className="card space-y-3 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">
                    Reordenar entregas por zona / ruta
                  </h2>
                  <p className="text-xs text-slate-500">
                    Ajusta la zona o sube/baja el orden y presiona Guardar orden.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={saveReorder}
                  disabled={savingOrder}
                  className="btn-primary py-2 text-xs"
                >
                  <Save className="h-4 w-4" />
                  {savingOrder ? 'Guardando...' : 'Guardar orden'}
                </button>
              </div>
              <div className="space-y-2">
                {reorderItems.map((it, idx) => (
                  <div
                    key={it.delivery_id}
                    className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3"
                  >
                    <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-900 text-xs font-bold text-white">
                      {idx + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-bold text-slate-900">{it.client_name}</p>
                      <p className="truncate text-xs text-slate-500">{it.address}</p>
                    </div>
                    <input
                      type="text"
                      value={it.zone}
                      onChange={(e) => {
                        const val = e.target.value;
                        setReorderItems((prev) =>
                          prev.map((p, i) => (i === idx ? { ...p, zone: val } : p))
                        );
                      }}
                      placeholder="Zona"
                      className="input-field w-32 py-1.5 text-xs"
                    />
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => moveOrder(idx, -1)}
                        disabled={idx === 0}
                        className="btn-secondary p-1.5"
                      >
                        <ArrowUp className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => moveOrder(idx, 1)}
                        disabled={idx === reorderItems.length - 1}
                        className="btn-secondary p-1.5"
                      >
                        <ArrowDown className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((k) => (
                <div key={k} className="card h-36 animate-pulse bg-white/80 p-4" />
              ))}
            </div>
          ) : items.length === 0 ? (
            <div className="card p-10 text-center">
              <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
                <Truck className="h-7 w-7" />
              </div>
              <h3 className="text-base font-bold text-slate-800">
                No hay entregas programadas para esta fecha
              </h3>
              <p className="mt-1 text-sm text-slate-500">
                Solo aparecen clientes activos, al día en sus pagos, sin suspensión vigente y cuyo
                plan incluya este día de la semana.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
              {items.map((item) => {
                const isBusy = updatingId === item.id;
                const waUrl = buildWhatsappDirectUrl(
                  item.client_phone,
                  `Hola ${item.client_name}, estamos en camino con tu comida de hoy.`
                );
                return (
                  <article
                    key={item.id}
                    className={`card flex flex-col justify-between p-4 transition ${
                      item.status === 'entregada'
                        ? 'border-emerald-200/90 bg-emerald-50/20'
                        : item.status === 'no_entregada'
                          ? 'border-rose-200/90 bg-rose-50/20'
                          : ''
                    }`}
                  >
                    <div>
                      {/* Top row */}
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="mb-1 flex flex-wrap items-center gap-1.5">
                            <span className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2 py-0.5 text-[11px] font-bold text-white">
                              <MapPin className="h-3 w-3" />
                              {item.zone || 'General'} #{item.route_order ?? 0}
                            </span>
                            {item.included_meals && (
                              <span className="rounded-lg bg-brand-50 px-2 py-0.5 text-[11px] font-semibold text-brand-700">
                                {item.included_meals}
                              </span>
                            )}
                          </div>
                          <Link
                            to={`/clientes/${item.client_id}`}
                            className="block truncate text-base font-extrabold text-slate-900 hover:text-brand-600"
                          >
                            {item.client_name}
                          </Link>
                        </div>
                        <StatusBadge status={item.status} />
                      </div>

                      {/* Address & Phone */}
                      <div className="mt-2.5 space-y-1 text-sm text-slate-700">
                        <p className="font-medium leading-snug">{item.address}</p>
                        {item.reference && (
                          <p className="text-xs text-slate-500">Ref: {item.reference}</p>
                        )}
                      </div>

                      {/* Allergies / Notes Highlight */}
                      {item.notes && (
                        <div className="mt-2.5 flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-bold text-amber-900">
                          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                          <span>Obs: {item.notes}</span>
                        </div>
                      )}

                      {/* Status details */}
                      <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs">
                        {item.delivered_at && (
                          <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-100/80 px-2.5 py-1 font-semibold text-emerald-800">
                            <Clock className="h-3.5 w-3.5" />
                            Entregado a las {formatTime(item.delivered_at)}
                          </span>
                        )}
                        {item.status === 'no_entregada' && item.failure_reason && (
                          <span className="rounded-lg bg-rose-100/80 px-2.5 py-1 font-semibold text-rose-800">
                            Motivo: {item.failure_reason}
                            {item.non_delivery_policy
                              ? ` • ${item.non_delivery_policy === 'reponer' ? 'Día repuesto' : 'Descontado a saldo'}`
                              : ''}
                          </span>
                        )}
                        {item.status === 'reprogramada' && item.rescheduled_to_date && (
                          <span className="inline-flex items-center gap-1 rounded-lg bg-sky-100/80 px-2.5 py-1 font-semibold text-sky-800">
                            <Calendar className="h-3.5 w-3.5" />
                            Reprogramada al {formatDate(item.rescheduled_to_date)}
                          </span>
                        )}
                      </div>
                    </div>

                    {/* Large Mobile Touch Action Buttons */}
                    <div className="mt-4 space-y-2 border-t border-slate-100 pt-3">
                      <div className="grid grid-cols-3 gap-2">
                        <button
                          type="button"
                          disabled={isBusy || item.status === 'entregada'}
                          onClick={() => markDelivered(item)}
                          className="flex min-h-[44px] flex-col items-center justify-center gap-0.5 rounded-xl bg-emerald-600 px-2 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-emerald-700 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-45"
                        >
                          <CheckCircle2 className="h-4 w-4" />
                          <span>Entregada</span>
                        </button>
                        <button
                          type="button"
                          disabled={isBusy || item.status === 'no_entregada'}
                          onClick={() => openFailModal(item)}
                          className="flex min-h-[44px] flex-col items-center justify-center gap-0.5 rounded-xl bg-rose-600 px-2 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-rose-700 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-45"
                        >
                          <XCircle className="h-4 w-4" />
                          <span>No entreg.</span>
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => openRescheduleModal(item)}
                          className="flex min-h-[44px] flex-col items-center justify-center gap-0.5 rounded-xl bg-sky-600 px-2 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-sky-700 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-45"
                        >
                          <RotateCcw className="h-4 w-4" />
                          <span>Reprog.</span>
                        </button>
                      </div>

                      {/* Quick contact row */}
                      {item.client_phone && (
                        <div className="flex items-center justify-between gap-2 pt-0.5">
                          <a
                            href={`tel:${item.client_phone}`}
                            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                          >
                            <Phone className="h-3.5 w-3.5" />
                            Llamar ({item.client_phone})
                          </a>
                          {waUrl && (
                            <a
                              href={waUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                            >
                              <MessageCircle className="h-3.5 w-3.5" />
                              WhatsApp
                            </a>
                          )}
                        </div>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </>
      ) : (
        /* History Tab (RF-39) */
        <div className="space-y-4">
          <div className="card p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div>
                <label className="label-field">Cliente</label>
                <select
                  value={histFilters.client_id}
                  onChange={(e) => setHistFilters((f) => ({ ...f, client_id: e.target.value }))}
                  className="input-field"
                >
                  <option value="">Todos los clientes</option>
                  {clientsList.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} ({c.dni})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label-field">Desde</label>
                <input
                  type="date"
                  value={histFilters.date_from}
                  onChange={(e) => setHistFilters((f) => ({ ...f, date_from: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Hasta</label>
                <input
                  type="date"
                  value={histFilters.date_to}
                  onChange={(e) => setHistFilters((f) => ({ ...f, date_to: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Estado</label>
                <select
                  value={histFilters.status}
                  onChange={(e) => setHistFilters((f) => ({ ...f, status: e.target.value }))}
                  className="input-field"
                >
                  <option value="">Todos</option>
                  <option value="pendiente">Pendiente</option>
                  <option value="entregada">Entregada</option>
                  <option value="no_entregada">No entregada</option>
                  <option value="reprogramada">Reprogramada</option>
                </select>
              </div>
              <div className="flex items-end">
                <button type="button" onClick={loadHistory} className="btn-primary w-full">
                  Filtrar historial
                </button>
              </div>
            </div>
          </div>

          <div className="card overflow-hidden">
            {historyLoading ? (
              <div className="p-8 text-center text-sm text-slate-500">Cargando historial...</div>
            ) : historyItems.length === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">
                No se encontraron entregas con los filtros seleccionados.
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
                      <th className="px-4 py-3">Detalle</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {historyItems.map((h) => (
                      <tr key={h.id} className="hover:bg-slate-50/70">
                        <td className="whitespace-nowrap px-4 py-3 font-semibold text-slate-800">
                          {formatDate(h.delivery_date)}
                        </td>
                        <td className="px-4 py-3">
                          <Link
                            to={`/clientes/${h.client_id}`}
                            className="font-semibold text-slate-900 hover:text-brand-600"
                          >
                            {h.client_name || `Cliente #${h.client_id}`}
                          </Link>
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                          {h.zone || h.zone_snapshot || 'General'}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3">
                          <StatusBadge status={h.status} size="xs" />
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                          {h.delivered_at ? formatTime(h.delivered_at) : '—'}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {h.failure_reason && (
                            <span className="text-rose-700">
                              {h.failure_reason}
                              {h.non_delivery_policy ? ` (${h.non_delivery_policy})` : ''}
                            </span>
                          )}
                          {h.rescheduled_to_date && (
                            <span className="text-sky-700">
                              Reprog. al {formatDate(h.rescheduled_to_date)}
                            </span>
                          )}
                          {!h.failure_reason && !h.rescheduled_to_date && (h.notes || '—')}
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

      {/* Modal No Entregada (RF-35, RF-38) */}
      <Modal
        open={Boolean(failModal)}
        onClose={() => setFailModal(null)}
        title="Registrar entrega fallida"
        subtitle={failModal ? `${failModal.client_name} • ${failModal.address}` : ''}
      >
        <form onSubmit={submitFail} className="space-y-4">
          <div>
            <label className="label-field">Motivo obligatorio *</label>
            <div className="mb-2 flex flex-wrap gap-1.5">
              {QUICK_FAILURE_REASONS.map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => setFailReason(r)}
                  className={`rounded-full border px-2.5 py-1 text-xs font-semibold transition ${
                    failReason === r
                      ? 'border-rose-500 bg-rose-50 text-rose-700'
                      : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {r}
                </button>
              ))}
            </div>
            <input
              type="text"
              required
              value={failReason}
              onChange={(e) => setFailReason(e.target.value)}
              placeholder="Describe el motivo de la no entrega..."
              className="input-field"
            />
          </div>

          <div>
            <label className="label-field">Política de compensación (RF-38)</label>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {['reponer', 'descontar'].map((pol) => (
                <label
                  key={pol}
                  className={`flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 transition ${
                    failPolicy === pol
                      ? 'border-brand-500 bg-brand-50/50'
                      : 'border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <input
                    type="radio"
                    name="non_delivery_policy"
                    value={pol}
                    checked={failPolicy === pol}
                    onChange={() => setFailPolicy(pol)}
                    className="mt-0.5 text-brand-600 focus:ring-brand-500"
                  />
                  <div>
                    <p className="text-xs font-bold text-slate-900">
                      {NON_DELIVERY_POLICY_LABELS[pol]}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      {pol === 'reponer'
                        ? 'Extiende la fecha de vencimiento en 1 día de servicio.'
                        : 'Acredita la tarifa diaria al saldo a favor del cliente.'}
                    </p>
                  </div>
                </label>
              ))}
            </div>
          </div>

          <div>
            <label className="label-field">Notas adicionales (opcional)</label>
            <textarea
              rows={2}
              value={failNotes}
              onChange={(e) => setFailNotes(e.target.value)}
              className="input-field"
              placeholder="Ej. Se intentó llamar 2 veces..."
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setFailModal(null)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={Boolean(updatingId)} className="btn-danger">
              {updatingId ? 'Guardando...' : 'Confirmar no entregada'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Modal Reprogramar (RF-35) */}
      <Modal
        open={Boolean(rescheduleModal)}
        onClose={() => setRescheduleModal(null)}
        title="Reprogramar entrega"
        subtitle={rescheduleModal ? rescheduleModal.client_name : ''}
      >
        <form onSubmit={submitReschedule} className="space-y-4">
          <div>
            <label className="label-field">Nueva fecha programada</label>
            <input
              type="date"
              required
              value={rescheduleDate}
              onChange={(e) => setRescheduleDate(e.target.value)}
              className="input-field"
            />
          </div>
          <div>
            <label className="label-field">Observaciones</label>
            <textarea
              rows={2}
              value={rescheduleNotes}
              onChange={(e) => setRescheduleNotes(e.target.value)}
              className="input-field"
              placeholder="Ej. Entregar mañana a pedido del cliente..."
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setRescheduleModal(null)}
              className="btn-secondary"
            >
              Cancelar
            </button>
            <button type="submit" disabled={Boolean(updatingId)} className="btn-primary">
              {updatingId ? 'Guardando...' : 'Confirmar reprogramación'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
