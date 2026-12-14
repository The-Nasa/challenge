import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Save,
  Upload,
  Plus,
  Trash2,
  Edit3,
  Users,
  RefreshCw,
} from 'lucide-react';
import { eventsApi } from '../api/eventsApi';
import { ticketsApi } from '../api/ticketsApi';
import { EVENT_CATEGORIES } from '../utils/constants';
import {
  formatCurrency,
  formatDateTimePE,
  limaLocalInputToIso,
  toLimaDateTimeLocalInput,
} from '../utils/format';
import { useToast } from '../context/ToastContext';
import StatusBadge from '../components/StatusBadge';
import CapacityBar from '../components/CapacityBar';
import ShareLinkButton from '../components/ShareLinkButton';
import Modal from '../components/Modal';

export default function EventEditorPage() {
  const { id } = useParams();
  const toast = useToast();

  const [event, setEvent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('details'); // 'details' | 'zones' | 'attendance'

  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const [uploadingCover, setUploadingCover] = useState(false);

  // Zone modal
  const [zoneModal, setZoneModal] = useState(null); // null | { mode: 'create'|'edit', zone }
  const [zoneForm, setZoneForm] = useState({
    name: '',
    price: '',
    total_capacity: '',
    max_per_order: '5',
  });
  const [savingZone, setSavingZone] = useState(false);

  // Live attendance
  const [attendance, setAttendance] = useState(null);
  const [loadingAtt, setLoadingAtt] = useState(false);

  const loadEvent = useCallback(async () => {
    setLoading(true);
    try {
      const data = await eventsApi.getEvent(id);
      setEvent(data);
      setForm({
        title: data.title || '',
        description: data.description || '',
        category: data.category || 'concierto',
        start_at: toLimaDateTimeLocalInput(data.start_at),
        end_at: toLimaDateTimeLocalInput(data.end_at),
        venue: data.venue || '',
        address: data.address || '',
        city: data.city || '',
      });
    } catch (err) {
      toast.error(err.detail || 'No se pudo cargar el evento.');
    } finally {
      setLoading(false);
    }
  }, [id, toast]);

  const loadAttendance = useCallback(async () => {
    setLoadingAtt(true);
    try {
      const data = await ticketsApi.getEventAttendance(Number(id));
      setAttendance(data);
    } catch (err) {
      toast.error(err.detail || 'No se pudo cargar la asistencia en vivo.');
    } finally {
      setLoadingAtt(false);
    }
  }, [id, toast]);

  useEffect(() => {
    loadEvent();
  }, [loadEvent]);

  useEffect(() => {
    if (tab === 'attendance') loadAttendance();
  }, [tab, loadAttendance]);

  const handleSaveDetails = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await eventsApi.updateEvent(id, {
        ...form,
        start_at: limaLocalInputToIso(form.start_at),
        end_at: limaLocalInputToIso(form.end_at),
      });
      setEvent(updated);
      toast.success('Datos del evento actualizados');
    } catch (err) {
      toast.error(err.detail || 'No se pudo actualizar el evento.');
    } finally {
      setSaving(false);
    }
  };

  const handleCoverUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingCover(true);
    try {
      const updated = await eventsApi.uploadCover(id, file);
      setEvent(updated);
      toast.success('Portada actualizada');
    } catch (err) {
      toast.error(err.detail || 'Imagen inválida (PNG/JPEG/WEBP, máx. 5MB).');
    } finally {
      setUploadingCover(false);
    }
  };

  const handleStatusChange = async (nextStatus) => {
    try {
      const updated = await eventsApi.updateEventStatus(id, nextStatus);
      setEvent(updated);
      toast.success(`Evento cambiado a ${nextStatus}`);
    } catch (err) {
      toast.error(err.detail || 'Transición de estado inválida.');
    }
  };

  const openCreateZone = () => {
    setZoneForm({ name: '', price: '', total_capacity: '100', max_per_order: '5' });
    setZoneModal({ mode: 'create' });
  };

  const openEditZone = (zone) => {
    setZoneForm({
      name: zone.name,
      price: String(zone.price),
      total_capacity: String(zone.total_capacity),
      max_per_order: String(zone.max_per_order),
    });
    setZoneModal({ mode: 'edit', zone });
  };

  const handleSaveZone = async (e) => {
    e.preventDefault();
    setSavingZone(true);
    try {
      const payload = {
        name: zoneForm.name.trim(),
        price: Number(zoneForm.price),
        total_capacity: Number(zoneForm.total_capacity),
        max_per_order: Number(zoneForm.max_per_order),
      };
      if (zoneModal.mode === 'create') {
        await eventsApi.createZone(id, payload);
        toast.success('Zona agregada correctamente');
      } else {
        await eventsApi.updateZone(id, zoneModal.zone.id, payload);
        toast.success('Zona actualizada (las órdenes anteriores conservan su precio original)');
      }
      setZoneModal(null);
      loadEvent();
    } catch (err) {
      toast.error(err.detail || 'No se pudo guardar la zona.');
    } finally {
      setSavingZone(false);
    }
  };

  const handleDeleteZone = async (zone) => {
    try {
      await eventsApi.deleteZone(id, zone.id);
      toast.success(`Zona "${zone.name}" eliminada`);
      loadEvent();
    } catch (err) {
      toast.error(err.detail || 'No se puede eliminar una zona con entradas vendidas o reservadas.');
    }
  };

  if (loading || !event || !form) {
    return <div className="tw-card p-10 text-center text-sm text-slate-500">Cargando editor...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/gestion/eventos"
          className="inline-flex items-center gap-2 text-sm font-semibold text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="w-4 h-4" />
          Volver a Gestión de Eventos
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={event.status} />
          <ShareLinkButton eventId={event.id} eventTitle={event.title} compact />
        </div>
      </div>

      {/* Header Banner */}
      <div className="tw-card p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">{event.title}</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            {formatDateTimePE(event.start_at)} • {event.venue}, {event.city}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {event.status === 'borrador' && (
            <button
              type="button"
              onClick={() => handleStatusChange('publicado')}
              className="tw-btn-primary min-h-[40px] text-xs"
            >
              Publicar evento
            </button>
          )}
          {(event.status === 'publicado' || event.status === 'agotado') && (
            <button
              type="button"
              onClick={() => handleStatusChange('finalizado')}
              className="tw-btn-dark min-h-[40px] text-xs"
            >
              Marcar finalizado
            </button>
          )}
          {event.status !== 'cancelado' && event.status !== 'finalizado' && (
            <button
              type="button"
              onClick={() => handleStatusChange('cancelado')}
              className="tw-btn-secondary min-h-[40px] text-xs text-red-700 border-red-200"
            >
              Cancelar evento
            </button>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="inline-flex p-1.5 rounded-2xl bg-stone-200/70 border border-stone-200 gap-1">
        {[
          { key: 'details', label: 'Datos y Portada' },
          { key: 'zones', label: `Zonas y Precios (${(event.zones || []).length})` },
          { key: 'attendance', label: 'Asistencia en Vivo' },
        ].map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`px-4 py-2 rounded-xl text-sm font-bold min-h-[40px] transition-all ${
              tab === t.key ? 'bg-obsidian-900 text-white shadow-sm' : 'text-slate-600'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'details' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <form onSubmit={handleSaveDetails} className="lg:col-span-2 tw-card p-6 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="sm:col-span-2">
                <label className="tw-label">Título</label>
                <input
                  type="text"
                  required
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  className="tw-input"
                />
              </div>

              <div>
                <label className="tw-label">Categoría</label>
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
                <label className="tw-label">Ciudad</label>
                <input
                  type="text"
                  required
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                  className="tw-input"
                />
              </div>

              <div>
                <label className="tw-label">Inicio (America/Lima)</label>
                <input
                  type="datetime-local"
                  required
                  value={form.start_at}
                  onChange={(e) => setForm({ ...form, start_at: e.target.value })}
                  className="tw-input"
                />
              </div>

              <div>
                <label className="tw-label">Fin (America/Lima)</label>
                <input
                  type="datetime-local"
                  required
                  value={form.end_at}
                  onChange={(e) => setForm({ ...form, end_at: e.target.value })}
                  className="tw-input"
                />
              </div>

              <div>
                <label className="tw-label">Recinto</label>
                <input
                  type="text"
                  required
                  value={form.venue}
                  onChange={(e) => setForm({ ...form, venue: e.target.value })}
                  className="tw-input"
                />
              </div>

              <div>
                <label className="tw-label">Dirección</label>
                <input
                  type="text"
                  required
                  value={form.address}
                  onChange={(e) => setForm({ ...form, address: e.target.value })}
                  className="tw-input"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="tw-label">Descripción</label>
                <textarea
                  rows={4}
                  required
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="tw-input resize-none"
                />
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button type="submit" disabled={saving} className="tw-btn-primary">
                <Save className="w-4 h-4" />
                {saving ? 'Guardando...' : 'Guardar cambios'}
              </button>
            </div>
          </form>

          {/* Cover Uploader */}
          <div className="tw-card p-6 space-y-4">
            <h2 className="font-display font-bold text-base text-slate-900">Imagen de portada</h2>
            <div className="h-44 rounded-2xl overflow-hidden bg-stone-100 border border-stone-200 flex items-center justify-center">
              {event.cover_image_url ? (
                <img
                  src={event.cover_image_url}
                  alt={event.title}
                  className="w-full h-full object-cover"
                />
              ) : (
                <p className="text-xs text-slate-400">Sin portada personalizada</p>
              )}
            </div>
            <label className="w-full tw-btn-secondary cursor-pointer">
              <Upload className="w-4 h-4" />
              <span>{uploadingCover ? 'Subiendo...' : 'Subir portada (PNG/JPG/WEBP)'}</span>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                className="hidden"
                disabled={uploadingCover}
                onChange={handleCoverUpload}
              />
            </label>
            <p className="text-[11px] text-slate-500">
              Validada en servidor por firma de archivo (magic bytes). Tamaño máximo 5 MB.
            </p>
          </div>
        </div>
      )}

      {tab === 'zones' && (
        <div className="tw-card p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display font-bold text-lg text-slate-900">
                Localidades / Zonas
              </h2>
              <p className="text-xs text-slate-500">
                Puedes ajustar precios sin afectar órdenes ya emitidas (inmutabilidad histórica RF-12).
              </p>
            </div>
            <button type="button" onClick={openCreateZone} className="tw-btn-primary text-sm">
              <Plus className="w-4 h-4" />
              Agregar zona
            </button>
          </div>

          <div className="space-y-3">
            {(event.zones || []).map((z) => (
              <div
                key={z.id}
                className="p-4 rounded-2xl border border-stone-200 bg-stone-50/50 flex flex-col md:flex-row md:items-center justify-between gap-4"
              >
                <div className="flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-3">
                    <h3 className="font-display font-bold text-base text-slate-900">{z.name}</h3>
                    <span className="tabular-price font-bold text-coral-700 bg-coral-50 px-2.5 py-0.5 rounded-lg text-sm">
                      {formatCurrency(z.price)}
                    </span>
                    <span className="text-xs text-slate-500">
                      Vendidas: <strong>{z.sold_capacity}</strong> • Reservadas:{' '}
                      <strong>{z.reserved_capacity}</strong> • Máx./orden: {z.max_per_order}
                    </span>
                  </div>
                  <div className="max-w-md">
                    <CapacityBar available={z.available_capacity} total={z.total_capacity} compact />
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => openEditZone(z)}
                    className="tw-btn-secondary min-h-[38px] px-3 text-xs"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                    Editar
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteZone(z)}
                    className="p-2.5 rounded-xl border border-red-200 text-red-600 hover:bg-red-50"
                    title="Eliminar zona"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'attendance' && (
        <div className="tw-card p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="font-display font-bold text-lg text-slate-900 flex items-center gap-2">
              <Users className="w-5 h-5 text-coral-600" />
              Asistencia en vivo del evento
            </h2>
            <button type="button" onClick={loadAttendance} className="tw-btn-secondary text-xs">
              <RefreshCw className={`w-4 h-4 ${loadingAtt ? 'animate-spin' : ''}`} />
              Actualizar
            </button>
          </div>

          {!attendance ? (
            <p className="text-sm text-slate-500">Cargando estadísticas de check-in...</p>
          ) : (
            <div className="space-y-5">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-4 rounded-xl bg-stone-50 border border-stone-200">
                  <p className="text-xs text-slate-500">Vendidas activas</p>
                  <p className="font-display font-bold text-2xl mt-1">{attendance.sold_tickets ?? 0}</p>
                </div>
                <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200">
                  <p className="text-xs text-emerald-700">Ingresaron</p>
                  <p className="font-display font-bold text-2xl text-emerald-800 mt-1">
                    {attendance.checked_in_tickets ?? 0}
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-amber-50 border border-amber-200">
                  <p className="text-xs text-amber-700">Pendientes</p>
                  <p className="font-display font-bold text-2xl text-amber-800 mt-1">
                    {attendance.pending_checkin_tickets ?? 0}
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-coral-50 border border-coral-200">
                  <p className="text-xs text-coral-700">Ocupación puerta</p>
                  <p className="font-display font-bold text-2xl text-coral-700 mt-1">
                    {Number(attendance.attendance_pct ?? 0).toFixed(1)}%
                  </p>
                </div>
              </div>

              <div className="space-y-3">
                {(attendance.by_zone || []).map((z) => (
                  <div key={z.zone_id || z.zone_name}>
                    <p className="text-sm font-bold text-slate-800 mb-1">{z.zone_name}</p>
                    <CapacityBar occupied={z.checked_in} total={z.sold} mode="attendance" compact />
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Create/Edit Zone Modal */}
      <Modal
        open={Boolean(zoneModal)}
        onClose={() => setZoneModal(null)}
        title={zoneModal?.mode === 'create' ? 'Agregar zona' : `Editar zona: ${zoneModal?.zone?.name}`}
        maxWidth="max-w-md"
        footer={
          <>
            <button type="button" onClick={() => setZoneModal(null)} className="tw-btn-secondary">
              Cancelar
            </button>
            <button type="submit" form="zone-form" disabled={savingZone} className="tw-btn-primary">
              {savingZone ? 'Guardando...' : 'Guardar zona'}
            </button>
          </>
        }
      >
        <form id="zone-form" onSubmit={handleSaveZone} className="space-y-4">
          <div>
            <label className="tw-label">Nombre de zona *</label>
            <input
              type="text"
              required
              minLength={2}
              value={zoneForm.name}
              onChange={(e) => setZoneForm({ ...zoneForm, name: e.target.value })}
              placeholder="Ej. VIP Platinum"
              className="tw-input"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="tw-label">Precio (S/) *</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={zoneForm.price}
                onChange={(e) => setZoneForm({ ...zoneForm, price: e.target.value })}
                className="tw-input font-mono"
              />
            </div>
            <div>
              <label className="tw-label">Aforo total *</label>
              <input
                type="number"
                min="1"
                required
                value={zoneForm.total_capacity}
                onChange={(e) => setZoneForm({ ...zoneForm, total_capacity: e.target.value })}
                className="tw-input font-mono"
              />
            </div>
          </div>
          <div>
            <label className="tw-label">Máximo por orden *</label>
            <input
              type="number"
              min="1"
              required
              value={zoneForm.max_per_order}
              onChange={(e) => setZoneForm({ ...zoneForm, max_per_order: e.target.value })}
              className="tw-input font-mono"
            />
          </div>
        </form>
      </Modal>
    </div>
  );
}
