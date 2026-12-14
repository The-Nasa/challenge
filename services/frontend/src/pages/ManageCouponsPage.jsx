import { useCallback, useEffect, useState } from 'react';
import { Tag, Plus, Power } from 'lucide-react';
import { paymentsApi } from '../api/paymentsApi';
import { eventsApi } from '../api/eventsApi';
import { useToast } from '../context/ToastContext';
import { formatCurrency, formatDateTimePE, limaLocalInputToIso } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import EmptyState from '../components/EmptyState';
import { SkeletonTable } from '../components/Skeleton';

const INITIAL_FORM = {
  code: '',
  discount_type: 'percentage',
  discount_value: '15',
  valid_from: '',
  valid_until: '',
  max_uses: '50',
  event_id: '',
  is_active: true,
};

export default function ManageCouponsPage() {
  const toast = useToast();
  const [coupons, setCoupons] = useState([]);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState(INITIAL_FORM);
  const [saving, setSaving] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [cData, eData] = await Promise.all([
        paymentsApi.listCoupons(),
        eventsApi.listEvents(),
      ]);
      setCoupons(Array.isArray(cData) ? cData : []);
      setEvents(Array.isArray(eData) ? eData : []);
    } catch (err) {
      toast.error(err.detail || 'No se pudieron cargar los cupones.');
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await paymentsApi.createCoupon({
        code: form.code.trim().toUpperCase(),
        discount_type: form.discount_type,
        discount_value: Number(form.discount_value),
        valid_from: limaLocalInputToIso(form.valid_from),
        valid_until: limaLocalInputToIso(form.valid_until),
        max_uses: Number(form.max_uses),
        event_id: form.event_id ? Number(form.event_id) : null,
        is_active: form.is_active,
      });
      toast.success('Cupón promocional creado');
      setCreateOpen(false);
      setForm(INITIAL_FORM);
      loadData();
    } catch (err) {
      toast.error(err.detail || 'No se pudo crear el cupón.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (coupon) => {
    try {
      await paymentsApi.updateCoupon(coupon.id, { is_active: !coupon.is_active });
      toast.success(`Cupón ${coupon.code} ${coupon.is_active ? 'desactivado' : 'activado'}`);
      loadData();
    } catch (err) {
      toast.error(err.detail || 'No se pudo actualizar el cupón.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
            Promociones y Descuentos
          </p>
          <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">
            Cupones Promocionales
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Configura códigos por porcentaje o monto fijo con límite de usos y vigencia.
          </p>
        </div>

        <button type="button" onClick={() => setCreateOpen(true)} className="tw-btn-primary">
          <Plus className="w-4 h-4" />
          Nuevo cupón
        </button>
      </div>

      {loading ? (
        <SkeletonTable rows={5} />
      ) : coupons.length === 0 ? (
        <EmptyState
          icon={Tag}
          title="No hay cupones registrados"
          description="Crea códigos promocionales para impulsar las ventas de tus eventos."
          action={
            <button type="button" onClick={() => setCreateOpen(true)} className="tw-btn-primary">
              <Plus className="w-4 h-4" />
              Crear primer cupón
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {coupons.map((c) => {
            const pct = c.max_uses > 0 ? Math.min(100, Math.round((c.current_uses / c.max_uses) * 100)) : 0;
            const eventTitle = events.find((e) => e.id === c.event_id)?.title;
            return (
              <div key={c.id} className="tw-card p-5 flex flex-col justify-between gap-4">
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-mono text-lg font-bold tracking-wider px-3 py-1 rounded-xl bg-obsidian-900 text-coral-400">
                      {c.code}
                    </span>
                    <StatusBadge status={c.is_active ? 'activo' : 'inactivo'} />
                  </div>

                  <p className="font-display font-bold text-2xl text-slate-900">
                    {c.discount_type === 'percentage'
                      ? `${c.discount_value}% OFF`
                      : `${formatCurrency(c.discount_value)} OFF`}
                  </p>

                  <div className="text-xs text-slate-600 space-y-1">
                    <p>
                      Alcance:{' '}
                      <strong className="text-slate-900">
                        {eventTitle || (c.event_id ? `Evento #${c.event_id}` : 'Todos los eventos')}
                      </strong>
                    </p>
                    <p>Desde: {formatDateTimePE(c.valid_from)}</p>
                    <p>Hasta: {formatDateTimePE(c.valid_until)}</p>
                  </div>

                  <div className="space-y-1">
                    <div className="flex justify-between text-xs font-semibold">
                      <span className="text-slate-500">Usos consumidos</span>
                      <span className="font-mono text-slate-900">
                        {c.current_uses} / {c.max_uses}
                      </span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-stone-200 overflow-hidden">
                      <div
                        className="h-full bg-coral-600 rounded-full"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => handleToggleActive(c)}
                  className="tw-btn-secondary w-full text-xs"
                >
                  <Power className="w-4 h-4" />
                  {c.is_active ? 'Desactivar cupón' : 'Activar cupón'}
                </button>
              </div>
            );
          })}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Crear cupón promocional"
        maxWidth="max-w-lg"
        footer={
          <>
            <button type="button" onClick={() => setCreateOpen(false)} className="tw-btn-secondary">
              Cancelar
            </button>
            <button type="submit" form="coupon-form" disabled={saving} className="tw-btn-primary">
              {saving ? 'Creando...' : 'Crear cupón'}
            </button>
          </>
        }
      >
        <form id="coupon-form" onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="tw-label">Código promocional *</label>
            <input
              type="text"
              required
              minLength={3}
              value={form.code}
              onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase().replace(/\s/g, '') })}
              placeholder="Ej. LIMA20"
              className="tw-input font-mono uppercase"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="tw-label">Tipo de descuento *</label>
              <select
                value={form.discount_type}
                onChange={(e) => setForm({ ...form, discount_type: e.target.value })}
                className="tw-input"
              >
                <option value="percentage">Porcentaje (%)</option>
                <option value="fixed">Monto fijo (S/)</option>
              </select>
            </div>
            <div>
              <label className="tw-label">
                Valor ({form.discount_type === 'percentage' ? '%' : 'S/'}) *
              </label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                max={form.discount_type === 'percentage' ? '100' : undefined}
                required
                value={form.discount_value}
                onChange={(e) => setForm({ ...form, discount_value: e.target.value })}
                className="tw-input font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="tw-label">Válido desde *</label>
              <input
                type="datetime-local"
                required
                value={form.valid_from}
                onChange={(e) => setForm({ ...form, valid_from: e.target.value })}
                className="tw-input"
              />
            </div>
            <div>
              <label className="tw-label">Válido hasta *</label>
              <input
                type="datetime-local"
                required
                value={form.valid_until}
                onChange={(e) => setForm({ ...form, valid_until: e.target.value })}
                className="tw-input"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="tw-label">Límite de usos *</label>
              <input
                type="number"
                min="1"
                required
                value={form.max_uses}
                onChange={(e) => setForm({ ...form, max_uses: e.target.value })}
                className="tw-input font-mono"
              />
            </div>
            <div>
              <label className="tw-label">Evento específico (opcional)</label>
              <select
                value={form.event_id}
                onChange={(e) => setForm({ ...form, event_id: e.target.value })}
                className="tw-input"
              >
                <option value="">Todos los eventos</option>
                {events.map((ev) => (
                  <option key={ev.id} value={ev.id}>
                    {ev.title}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </form>
      </Modal>
    </div>
  );
}
