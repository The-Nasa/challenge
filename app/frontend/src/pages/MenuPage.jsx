import { useCallback, useEffect, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Copy,
  Edit2,
  ExternalLink,
  MessageCircle,
  UtensilsCrossed,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import {
  formatDate,
  getDayNameEs,
  getMondayOfWeekISO,
  shiftDaysISO,
  todayLimaISO,
} from '../utils/format';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

export default function MenuPage() {
  const { isAdmin } = useAuth();
  const toast = useToast();

  const today = todayLimaISO();
  const [weekStart, setWeekStart] = useState(() => getMondayOfWeekISO(today));
  const [weekData, setWeekData] = useState(null);
  const [todayShareUrl, setTodayShareUrl] = useState(null);
  const [loading, setLoading] = useState(true);

  const [editDay, setEditDay] = useState(null);
  const [form, setForm] = useState({
    entrada: '',
    plato_fondo: '',
    bebida: '',
    postre: '',
    notes: '',
  });
  const [saving, setSaving] = useState(false);
  const [copying, setCopying] = useState(false);

  const loadWeek = useCallback(async () => {
    setLoading(true);
    try {
      const [week, todayRes] = await Promise.all([
        api.get('/api/v1/menus/week', { week_start: weekStart }),
        api.get('/api/v1/menus/today').catch(() => null),
      ]);
      setWeekData(week);
      setTodayShareUrl(todayRes?.whatsapp_share_url || null);
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar el menú semanal.');
    } finally {
      setLoading(false);
    }
  }, [weekStart, toast]);

  useEffect(() => {
    loadWeek();
  }, [loadWeek]);

  const openEditDay = (dayItem) => {
    const m = dayItem.menu || {};
    setEditDay(dayItem);
    setForm({
      entrada: m.entrada || '',
      plato_fondo: m.plato_fondo || '',
      bebida: m.bebida || '',
      postre: m.postre || '',
      notes: m.notes || '',
    });
  };

  const submitMenu = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.put(`/api/v1/menus/${editDay.menu_date}`, {
        entrada: form.entrada.trim(),
        plato_fondo: form.plato_fondo.trim(),
        bebida: form.bebida.trim(),
        postre: form.postre.trim(),
        notes: form.notes.trim(),
      });
      toast.success(`Menú del ${formatDate(editDay.menu_date)} guardado.`);
      setEditDay(null);
      await loadWeek();
    } catch (err) {
      toast.error(err.message || 'No se pudo guardar el menú.');
    } finally {
      setSaving(false);
    }
  };

  const handleCopyPreviousWeek = async () => {
    const prevWeek = shiftDaysISO(weekStart, -7);
    if (
      !window.confirm(
        `¿Copiar el menú de la semana del ${formatDate(prevWeek)} hacia la semana actual (${formatDate(weekStart)})?`
      )
    ) {
      return;
    }
    setCopying(true);
    try {
      const res = await api.post('/api/v1/menus/copy-week', {
        source_week_start: prevWeek,
        target_week_start: weekStart,
        overwrite: true,
      });
      toast.success(`Se copiaron ${res?.copied_count ?? 0} día(s) desde la semana anterior.`);
      await loadWeek();
    } catch (err) {
      toast.error(err.message || 'No se pudo copiar la semana anterior.');
    } finally {
      setCopying(false);
    }
  };

  const publicUrl = `${window.location.origin}/menu-hoy`;

  const copyPublicLink = async () => {
    try {
      await navigator.clipboard.writeText(publicUrl);
      toast.success('Enlace público /menu-hoy copiado.');
    } catch {
      toast.info(`Enlace público: ${publicUrl}`);
    }
  };

  const whatsappUrl =
    todayShareUrl ||
    `https://wa.me/?text=${encodeURIComponent(
      `🍽️ Consulta el menú de hoy aquí: ${publicUrl}`
    )}`;

  const days = weekData?.days || [];

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Menú del Día y Planificador Semanal
          </h1>
          <p className="text-sm text-slate-500">
            Organiza entrada, fondo, bebida y postre de la semana y compártelo por WhatsApp
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href="/menu-hoy"
            target="_blank"
            rel="noopener noreferrer"
            className="btn-secondary py-2 text-xs"
          >
            <ExternalLink className="h-4 w-4" />
            Vista pública
          </a>
          <button type="button" onClick={copyPublicLink} className="btn-secondary py-2 text-xs">
            <Copy className="h-4 w-4" />
            Copiar enlace
          </button>
          <a
            href={whatsappUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-whatsapp py-2 text-xs"
          >
            <MessageCircle className="h-4 w-4" />
            Compartir WhatsApp
          </a>
        </div>
      </div>

      {/* Week Navigation Bar */}
      <div className="card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setWeekStart((w) => shiftDaysISO(w, -7))}
            className="btn-secondary px-2.5 py-2"
            aria-label="Semana anterior"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <div className="rounded-xl bg-slate-100 px-3.5 py-2 text-xs font-bold text-slate-800 sm:text-sm">
            Semana: {formatDate(weekData?.week_start || weekStart)} —{' '}
            {formatDate(weekData?.week_end || shiftDaysISO(weekStart, 6))}
          </div>
          <button
            type="button"
            onClick={() => setWeekStart((w) => shiftDaysISO(w, 7))}
            className="btn-secondary px-2.5 py-2"
            aria-label="Semana siguiente"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setWeekStart(getMondayOfWeekISO(today))}
            className="btn-secondary px-3 py-2 text-xs"
          >
            Esta semana
          </button>
        </div>

        {isAdmin && (
          <button
            type="button"
            onClick={handleCopyPreviousWeek}
            disabled={copying}
            className="btn-primary py-2 text-xs"
          >
            <Copy className="h-4 w-4" />
            {copying ? 'Copiando...' : 'Copiar semana anterior'}
          </button>
        )}
      </div>

      {/* 7-Day Grid */}
      {loading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="card h-52 animate-pulse bg-white/80 p-4" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {days.map((d) => {
            const isToday = d.menu_date === today;
            const m = d.menu;
            return (
              <div
                key={d.menu_date}
                className={`card flex flex-col justify-between p-4 transition ${
                  isToday ? 'border-brand-400 ring-2 ring-brand-500/20' : ''
                }`}
              >
                <div>
                  <div className="mb-3 flex items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                    <div>
                      <p className="text-sm font-extrabold text-slate-900">
                        {d.day_name_es || getDayNameEs(d.menu_date)}
                      </p>
                      <p className="text-xs text-slate-500">{formatDate(d.menu_date)}</p>
                    </div>
                    {isToday && (
                      <span className="rounded-full bg-brand-600 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-white">
                        Hoy
                      </span>
                    )}
                  </div>

                  {m ? (
                    <dl className="space-y-2 text-xs">
                      <div>
                        <dt className="font-semibold text-slate-400">Entrada</dt>
                        <dd className="font-bold text-slate-800">{m.entrada}</dd>
                      </div>
                      <div>
                        <dt className="font-semibold text-slate-400">Plato de fondo</dt>
                        <dd className="text-sm font-extrabold text-brand-700">{m.plato_fondo}</dd>
                      </div>
                      <div>
                        <dt className="font-semibold text-slate-400">Bebida</dt>
                        <dd className="font-bold text-slate-800">{m.bebida}</dd>
                      </div>
                      <div>
                        <dt className="font-semibold text-slate-400">Postre</dt>
                        <dd className="font-bold text-slate-800">{m.postre}</dd>
                      </div>
                      {m.notes && (
                        <p className="rounded-lg bg-slate-50 p-2 text-[11px] text-slate-600">
                          {m.notes}
                        </p>
                      )}
                    </dl>
                  ) : (
                    <div className="py-6 text-center text-xs text-slate-400">
                      <UtensilsCrossed className="mx-auto mb-1.5 h-6 w-6 opacity-40" />
                      Sin menú registrado
                    </div>
                  )}
                </div>

                {isAdmin && (
                  <div className="mt-4 border-t border-slate-100 pt-3">
                    <button
                      type="button"
                      onClick={() => openEditDay(d)}
                      className="btn-secondary w-full py-2 text-xs"
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                      {m ? 'Editar menú' : 'Registrar menú'}
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Modal: Edit Daily Menu */}
      <Modal
        open={Boolean(editDay)}
        onClose={() => setEditDay(null)}
        title={`Menú del ${editDay ? editDay.day_name_es || getDayNameEs(editDay.menu_date) : ''}`}
        subtitle={editDay ? formatDate(editDay.menu_date) : ''}
      >
        <form onSubmit={submitMenu} className="space-y-4">
          <div>
            <label className="label-field">Entrada *</label>
            <input
              type="text"
              required
              value={form.entrada}
              onChange={(e) => setForm((f) => ({ ...f, entrada: e.target.value }))}
              placeholder="Ej. Causa rellena de pollo"
              className="input-field"
            />
          </div>
          <div>
            <label className="label-field">Plato de fondo *</label>
            <input
              type="text"
              required
              value={form.plato_fondo}
              onChange={(e) => setForm((f) => ({ ...f, plato_fondo: e.target.value }))}
              placeholder="Ej. Lomo saltado con arroz"
              className="input-field"
            />
          </div>
          <div>
            <label className="label-field">Bebida *</label>
            <input
              type="text"
              required
              value={form.bebida}
              onChange={(e) => setForm((f) => ({ ...f, bebida: e.target.value }))}
              placeholder="Ej. Chicha morada helada"
              className="input-field"
            />
          </div>
          <div>
            <label className="label-field">Postre *</label>
            <input
              type="text"
              required
              value={form.postre}
              onChange={(e) => setForm((f) => ({ ...f, postre: e.target.value }))}
              placeholder="Ej. Mazamorra morada"
              className="input-field"
            />
          </div>
          <div>
            <label className="label-field">Notas adicionales (opcional)</label>
            <input
              type="text"
              value={form.notes}
              onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
              placeholder="Ej. Opción vegetariana disponible"
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditDay(null)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Guardando...' : 'Guardar menú'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
