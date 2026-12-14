import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Plus,
  Search,
  Edit3,
  Trash2,
  Calendar,
  MapPin,
  CheckCircle2,
  XCircle,
  Flag,
} from 'lucide-react';
import { eventsApi } from '../api/eventsApi';
import { EVENT_CATEGORIES } from '../utils/constants';
import { formatDateTimePE, limaLocalInputToIso } from '../utils/format';
import { useToast } from '../context/ToastContext';
import StatusBadge from '../components/StatusBadge';
import CapacityBar from '../components/CapacityBar';
import ShareLinkButton from '../components/ShareLinkButton';
import Modal from '../components/Modal';
import ConfirmReasonModal from '../components/ConfirmReasonModal';
import EmptyState from '../components/EmptyState';
import { SkeletonTable } from '../components/Skeleton';

const INITIAL_EVENT_FORM = {
  title: '',
  description: '',
  category: 'concierto',
  start_at: '',
  end_at: '',
  venue: '',
  address: '',
  city: 'Lima',
  status: 'borrador',
  zone_name: 'General',
  zone_price: '80',
  zone_capacity: '100',
  zone_max_per_order: '5',
};

export default function ManageEventsPage() {
  const toast = useToast();
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState(INITIAL_EVENT_FORM);
  const [saving, setSaving] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadEvents = useCallback(async () => {
    setLoading(true);
    try {
      const data = await eventsApi.listEvents({
        search: search.trim(),
        status: statusFilter,
      });
      setEvents(Array.isArray(data) ? data : []);
    } catch (err) {
      toast.error(err.detail || 'No se pudieron cargar los eventos.');
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, toast]);

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        title: form.title.trim(),
        description: form.description.trim(),
        category: form.category,
        start_at: limaLocalInputToIso(form.start_at),
        end_at: limaLocalInputToIso(form.end_at),
        venue: form.venue.trim(),
        address: form.address.trim(),
        city: form.city.trim(),
        status: form.status,
        zones: form.zone_name.trim()
          ? [
              {
                name: form.zone_name.trim(),
                price: Number(form.zone_price),
                total_capacity: Number(form.zone_capacity),
                max_per_order: Number(form.zone_max_per_order),
              },
            ]
          : [],
      };
      await eventsApi.createEvent(payload);
      toast.success('Evento creado correctamente');
      setCreateOpen(false);
      setForm(INITIAL_EVENT_FORM);
      loadEvents();
    } catch (err) {
      toast.error(err.detail || 'No se pudo crear el evento.');
    } finally {
      setSaving(false);
    }
  };

  const handleStatusChange = async (eventId, nextStatus) => {
    try {
      await eventsApi.updateEventStatus(eventId, nextStatus);
      toast.success(`Estado actualizado a ${nextStatus}`);
      loadEvents();
    } catch (err) {
      toast.error(err.detail || 'No se pudo cambiar el estado del evento.');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await eventsApi.deleteEvent(deleteTarget.id);
      toast.success('Evento eliminado');
      setDeleteTarget(null);
      loadEvents();
    } catch (err) {
      toast.error(err.detail || 'No se puede eliminar un evento con ventas o reservas.');
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
            Gestión de Cartelera
          </p>
          <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">Eventos y Zonas</h1>
          <p className="text-sm text-slate-500 mt-1">
            Crea eventos, administra localidades, controla estados y monitorea el aforo en vivo.
          </p>
        </div>

        <button type="button" onClick={() => setCreateOpen(true)} className="tw-btn-primary">
          <Plus className="w-4 h-4" />
          <span>Nuevo evento</span>
        </button>
      </div>

      {/* Filters */}
      <div className="tw-card p-4 grid grid-cols-1 md:grid-cols-[1fr_220px] gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar evento por título, ciudad o recinto..."
            className="tw-input pl-10"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="tw-input"
        >
          <option value="">Todos los estados</option>
          <option value="borrador">Borrador</option>
          <option value="publicado">Publicado</option>
          <option value="agotado">Agotado</option>
          <option value="finalizado">Finalizado</option>
          <option value="cancelado">Cancelado</option>
        </select>
      </div>

      {/* List */}
      {loading ? (
        <SkeletonTable rows={5} />
      ) : events.length === 0 ? (
        <EmptyState
          icon={Calendar}
          title="No hay eventos registrados"
          description="Crea tu primer evento con localidades y publícalo en el catálogo."
          action={
            <button type="button" onClick={() => setCreateOpen(true)} className="tw-btn-primary">
              <Plus className="w-4 h-4" />
              Crear evento
            </button>
          }
        />
      ) : (
        <div className="space-y-4">
          {events.map((ev) => (
            <div
              key={ev.id}
              className="tw-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-5"
            >
              <div className="space-y-2 flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={ev.status} />
                  <span className="text-xs font-mono uppercase text-slate-400">{ev.category}</span>
                  <span className="text-xs text-slate-500">
                    • {(ev.zones || []).length} zonas
                  </span>
                </div>
                <h2 className="font-display font-bold text-xl text-slate-900 truncate">
                  {ev.title}
                </h2>
                <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1.5">
                    <Calendar className="w-3.5 h-3.5 text-coral-600" />
                    {formatDateTimePE(ev.start_at)}
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin className="w-3.5 h-3.5 text-slate-400" />
                    {ev.venue}, {ev.city}
                  </span>
                </div>
                <div className="max-w-md pt-1">
                  <CapacityBar
                    available={ev.available_capacity}
                    total={ev.total_capacity}
                    compact
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {(ev.status === 'publicado' || ev.status === 'agotado') && (
                  <ShareLinkButton eventId={ev.id} eventTitle={ev.title} compact />
                )}

                {ev.status === 'borrador' && (
                  <button
                    type="button"
                    onClick={() => handleStatusChange(ev.id, 'publicado')}
                    className="inline-flex items-center gap-1.5 min-h-[38px] px-3 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Publicar
                  </button>
                )}

                {(ev.status === 'publicado' || ev.status === 'agotado') && (
                  <button
                    type="button"
                    onClick={() => handleStatusChange(ev.id, 'finalizado')}
                    className="tw-btn-secondary min-h-[38px] px-3 text-xs"
                  >
                    <Flag className="w-3.5 h-3.5" />
                    Finalizar
                  </button>
                )}

                {ev.status !== 'cancelado' && ev.status !== 'finalizado' && (
                  <button
                    type="button"
                    onClick={() => handleStatusChange(ev.id, 'cancelado')}
                    className="tw-btn-secondary min-h-[38px] px-3 text-xs text-amber-800 border-amber-200 hover:bg-amber-50"
                  >
                    <XCircle className="w-3.5 h-3.5" />
                    Cancelar
                  </button>
                )}

                <Link
                  to={`/gestion/eventos/${ev.id}`}
                  className="tw-btn-dark min-h-[38px] px-3.5 text-xs"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                  Editar / Zonas
                </Link>

                <button
                  type="button"
                  onClick={() => setDeleteTarget(ev)}
                  title="Eliminar evento"
                  className="p-2.5 rounded-xl border border-red-200 text-red-600 hover:bg-red-50 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Event Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Crear nuevo evento"
        subtitle="Puedes incluir una primera localidad y agregar más zonas luego."
        maxWidth="max-w-2xl"
        footer={
          <>
            <button type="button" onClick={() => setCreateOpen(false)} className="tw-btn-secondary">
              Cancelar
            </button>
            <button type="submit" form="create-event-form" disabled={saving} className="tw-btn-primary">
              {saving ? 'Guardando...' : 'Crear evento'}
            </button>
          </>
        }
      >
        <form id="create-event-form" onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label className="tw-label">Título del evento *</label>
              <input
                type="text"
                required
                minLength={3}
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="Ej. Festival Indie Lima 2026"
                className="tw-input"
              />
            </div>

            <div>
              <label className="tw-label">Categoría *</label>
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="tw-input"
              >
                {EVENT_CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="tw-label">Estado inicial</label>
              <select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
                className="tw-input"
              >
                <option value="borrador">Borrador</option>
                <option value="publicado">Publicado</option>
              </select>
            </div>

            <div>
              <label className="tw-label">Inicio (America/Lima) *</label>
              <input
                type="datetime-local"
                required
                value={form.start_at}
                onChange={(e) => setForm({ ...form, start_at: e.target.value })}
                className="tw-input"
              />
            </div>

            <div>
              <label className="tw-label">Fin (America/Lima) *</label>
              <input
                type="datetime-local"
                required
                value={form.end_at}
                onChange={(e) => setForm({ ...form, end_at: e.target.value })}
                className="tw-input"
              />
            </div>

            <div>
              <label className="tw-label">Recinto *</label>
              <input
                type="text"
                required
                value={form.venue}
                onChange={(e) => setForm({ ...form, venue: e.target.value })}
                placeholder="Ej. Arena Costa Verde"
                className="tw-input"
              />
            </div>

            <div>
              <label className="tw-label">Ciudad *</label>
              <input
                type="text"
                required
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                placeholder="Lima"
                className="tw-input"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="tw-label">Dirección *</label>
              <input
                type="text"
                required
                value={form.address}
                onChange={(e) => setForm({ ...form, address: e.target.value })}
                placeholder="Circuito de Playas s/n, San Miguel"
                className="tw-input"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="tw-label">Descripción *</label>
              <textarea
                rows={3}
                required
                minLength={5}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Detalle de artistas, horarios de ingreso y recomendaciones..."
                className="tw-input resize-none"
              />
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-stone-50 border border-stone-200 space-y-3">
            <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
              Zona inicial (obligatoria para publicar)
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="col-span-2 sm:col-span-1">
                <label className="tw-label">Nombre</label>
                <input
                  type="text"
                  value={form.zone_name}
                  onChange={(e) => setForm({ ...form, zone_name: e.target.value })}
                  className="tw-input"
                />
              </div>
              <div>
                <label className="tw-label">Precio (S/)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={form.zone_price}
                  onChange={(e) => setForm({ ...form, zone_price: e.target.value })}
                  className="tw-input font-mono"
                />
              </div>
              <div>
                <label className="tw-label">Aforo</label>
                <input
                  type="number"
                  min="1"
                  value={form.zone_capacity}
                  onChange={(e) => setForm({ ...form, zone_capacity: e.target.value })}
                  className="tw-input font-mono"
                />
              </div>
              <div>
                <label className="tw-label">Máx./orden</label>
                <input
                  type="number"
                  min="1"
                  value={form.zone_max_per_order}
                  onChange={(e) => setForm({ ...form, zone_max_per_order: e.target.value })}
                  className="tw-input font-mono"
                />
              </div>
            </div>
          </div>
        </form>
      </Modal>

      {/* Delete Confirm Modal */}
      <ConfirmReasonModal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleDelete}
        title={`Eliminar "${deleteTarget?.title || ''}"`}
        description="Solo se pueden eliminar eventos que no tengan entradas vendidas ni reservadas. Si ya tiene ventas, usa la opción Cancelar."
        confirmLabel="Eliminar evento"
        requireReason={false}
        loading={deleting}
        danger
      />
    </div>
  );
}
