import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Edit2,
  Eye,
  MapPin,
  Phone,
  Power,
  Search,
  UserPlus,
  Users,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { formatCurrency } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

const STATUS_TABS = [
  { key: 'todos', label: 'Todos' },
  { key: 'activo', label: 'Activos' },
  { key: 'suspendido', label: 'Suspendidos' },
  { key: 'moroso', label: 'Morosos' },
  { key: 'inactivo', label: 'Inactivos' },
];

const EMPTY_FORM = {
  full_name: '',
  dni: '',
  phone: '',
  address: '',
  reference: '',
  zone: 'General',
  route_order: 0,
  email: '',
  notes: '',
};

export default function ClientsPage() {
  const { isAdmin } = useAuth();
  const toast = useToast();
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('todos');
  const [zoneFilter, setZoneFilter] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editingClient, setEditingClient] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  const loadClients = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get('/api/v1/clients', {
        search: search.trim() || undefined,
        status: statusFilter,
        zone: zoneFilter || undefined,
      });
      setClients(Array.isArray(data) ? data : []);
    } catch (err) {
      toast.error(err.message || 'Error al cargar clientes.');
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, zoneFilter, toast]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadClients();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadClients]);

  const zones = Array.from(new Set(clients.map((c) => c.zone).filter(Boolean))).sort();

  const openCreate = () => {
    setEditingClient(null);
    setForm(EMPTY_FORM);
    setFormError('');
    setModalOpen(true);
  };

  const openEdit = (client) => {
    setEditingClient(client);
    setForm({
      full_name: client.full_name || '',
      dni: client.dni || '',
      phone: client.phone || '',
      address: client.address || '',
      reference: client.reference || '',
      zone: client.zone || 'General',
      route_order: client.route_order ?? 0,
      email: client.email || '',
      notes: client.notes || '',
    });
    setFormError('');
    setModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');

    if (!/^\d{8}$/.test(form.dni.trim())) {
      setFormError('El DNI debe tener exactamente 8 dígitos numéricos.');
      return;
    }
    if (!/^\d{9}$/.test(form.phone.trim())) {
      setFormError('El celular debe tener exactamente 9 dígitos numéricos.');
      return;
    }

    setSaving(true);
    try {
      const payload = {
        full_name: form.full_name.trim(),
        dni: form.dni.trim(),
        phone: form.phone.trim(),
        address: form.address.trim(),
        reference: form.reference.trim(),
        zone: form.zone.trim() || 'General',
        route_order: Number(form.route_order) || 0,
        email: form.email.trim() || null,
        notes: form.notes.trim(),
      };
      if (editingClient) {
        await api.put(`/api/v1/clients/${editingClient.id}`, payload);
        toast.success('Cliente actualizado correctamente.');
      } else {
        await api.post('/api/v1/clients', payload);
        toast.success('Cliente registrado correctamente.');
      }
      setModalOpen(false);
      await loadClients();
    } catch (err) {
      setFormError(err.message || 'No se pudo guardar el cliente.');
    } finally {
      setSaving(false);
    }
  };

  const toggleStatus = async (client) => {
    const nextActive = !client.is_active;
    const actionText = nextActive ? 'activar' : 'desactivar';
    if (!window.confirm(`¿Deseas ${actionText} al cliente "${client.full_name}"?`)) return;
    try {
      await api.patch(`/api/v1/clients/${client.id}/status`, { is_active: nextActive });
      toast.success(`Cliente ${nextActive ? 'activado' : 'desactivado'} correctamente.`);
      await loadClients();
    } catch (err) {
      toast.error(err.message || 'No se pudo actualizar el estado del cliente.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Clientes
          </h1>
          <p className="text-sm text-slate-500">
            Padrón de pensionistas, búsqueda rápida por nombre, DNI o celular
          </p>
        </div>
        {isAdmin && (
          <button type="button" onClick={openCreate} className="btn-primary">
            <UserPlus className="h-4 w-4" />
            Nuevo cliente
          </button>
        )}
      </div>

      {/* Filters */}
      <div className="card space-y-3 p-4">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar por nombre, DNI (8 dígitos) o celular (9 dígitos)..."
              className="input-field pl-10"
            />
          </div>
          {zones.length > 0 && (
            <select
              value={zoneFilter}
              onChange={(e) => setZoneFilter(e.target.value)}
              className="input-field sm:w-48"
            >
              <option value="">Todas las zonas</option>
              {zones.map((z) => (
                <option key={z} value={z}>
                  {z}
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="flex flex-wrap gap-1.5">
          {STATUS_TABS.map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => setStatusFilter(t.key)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-bold transition ${
                statusFilter === t.key
                  ? 'bg-brand-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Results */}
      {loading ? (
        <div className="card p-8 text-center text-sm text-slate-500">Cargando clientes...</div>
      ) : clients.length === 0 ? (
        <div className="card p-10 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
            <Users className="h-6 w-6" />
          </div>
          <p className="text-base font-bold text-slate-800">No se encontraron clientes</p>
          <p className="mt-1 text-sm text-slate-500">
            Prueba cambiando los filtros o registra un nuevo cliente.
          </p>
        </div>
      ) : (
        <>
          {/* Mobile Cards */}
          <div className="space-y-3 md:hidden">
            {clients.map((c) => (
              <div key={c.id} className="card p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <Link
                      to={`/clientes/${c.id}`}
                      className="block truncate text-base font-bold text-slate-900 hover:text-brand-600"
                    >
                      {c.full_name}
                    </Link>
                    <p className="text-xs text-slate-500">
                      DNI: {c.dni} • Cel: {c.phone}
                    </p>
                  </div>
                  <StatusBadge status={c.derived_status || (c.is_active ? 'activo' : 'inactivo')} size="xs" />
                </div>

                <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5 text-slate-400" />
                    {c.zone || 'General'} (#{c.route_order ?? 0})
                  </span>
                  {c.current_subscription?.plan_name && (
                    <span className="font-semibold text-slate-800">
                      {c.current_subscription.plan_name}
                    </span>
                  )}
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-xs">
                  <div className="flex gap-3">
                    {Number(c.pending_debt || 0) > 0 && (
                      <span className="font-bold text-rose-600">
                        Deuda: {formatCurrency(c.pending_debt)}
                      </span>
                    )}
                    {Number(c.credit_balance || 0) > 0 && (
                      <span className="font-bold text-emerald-600">
                        Saldo: {formatCurrency(c.credit_balance)}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Link to={`/clientes/${c.id}`} className="btn-secondary px-2.5 py-1.5 text-xs">
                      <Eye className="h-3.5 w-3.5" />
                      Ficha
                    </Link>
                    {isAdmin && (
                      <button
                        type="button"
                        onClick={() => openEdit(c)}
                        className="btn-secondary px-2.5 py-1.5 text-xs"
                        aria-label="Editar cliente"
                      >
                        <Edit2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Desktop Table */}
          <div className="card hidden overflow-hidden md:block">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Cliente</th>
                    <th className="px-4 py-3">DNI / Celular</th>
                    <th className="px-4 py-3">Zona / Ruta</th>
                    <th className="px-4 py-3">Estado</th>
                    <th className="px-4 py-3">Plan actual</th>
                    <th className="px-4 py-3 text-right">Deuda / Saldo</th>
                    <th className="px-4 py-3 text-right">Acciones</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {clients.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <Link
                          to={`/clientes/${c.id}`}
                          className="font-bold text-slate-900 hover:text-brand-600"
                        >
                          {c.full_name}
                        </Link>
                        <p className="max-w-xs truncate text-xs text-slate-500">{c.address}</p>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs">
                        <p className="font-semibold text-slate-800">{c.dni}</p>
                        <p className="flex items-center gap-1 text-slate-500">
                          <Phone className="h-3 w-3" />
                          {c.phone}
                        </p>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                        <span className="font-semibold text-slate-800">{c.zone || 'General'}</span>
                        <span className="ml-1 text-slate-400">#{c.route_order ?? 0}</span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <StatusBadge
                          status={c.derived_status || (c.is_active ? 'activo' : 'inactivo')}
                          size="xs"
                        />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">
                        {c.current_subscription?.plan_name ||
                          c.current_subscription?.plan_name_snapshot || (
                            <span className="text-slate-400">Sin plan activo</span>
                          )}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right text-xs">
                        {Number(c.pending_debt || 0) > 0 ? (
                          <p className="font-bold text-rose-600">
                            Deuda: {formatCurrency(c.pending_debt)}
                          </p>
                        ) : (
                          <p className="text-slate-400">S/ 0.00</p>
                        )}
                        {Number(c.credit_balance || 0) > 0 && (
                          <p className="font-semibold text-emerald-600">
                            A favor: {formatCurrency(c.credit_balance)}
                          </p>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <Link
                            to={`/clientes/${c.id}`}
                            className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                          >
                            Ver ficha
                          </Link>
                          {isAdmin && (
                            <>
                              <button
                                type="button"
                                onClick={() => openEdit(c)}
                                className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 hover:text-brand-600"
                                title="Editar"
                              >
                                <Edit2 className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={() => toggleStatus(c)}
                                className={`rounded-lg border p-1.5 ${
                                  c.is_active
                                    ? 'border-rose-200 text-rose-600 hover:bg-rose-50'
                                    : 'border-emerald-200 text-emerald-600 hover:bg-emerald-50'
                                }`}
                                title={c.is_active ? 'Desactivar cliente' : 'Reactivar cliente'}
                              >
                                <Power className="h-3.5 w-3.5" />
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Create / Edit Client Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingClient ? 'Editar cliente' : 'Registrar nuevo cliente'}
        subtitle="DNI (8 dígitos) y celular (9 dígitos) son únicos por cliente"
        size="lg"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {formError}
            </div>
          )}

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="label-field">Nombres y apellidos *</label>
              <input
                type="text"
                required
                value={form.full_name}
                onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))}
                placeholder="Ej. Juan Pérez García"
                className="input-field"
              />
            </div>

            <div>
              <label className="label-field">DNI (8 dígitos) *</label>
              <input
                type="text"
                required
                maxLength={8}
                inputMode="numeric"
                value={form.dni}
                onChange={(e) =>
                  setForm((f) => ({ ...f, dni: e.target.value.replace(/\D/g, '').slice(0, 8) }))
                }
                placeholder="12345678"
                className="input-field"
              />
            </div>

            <div>
              <label className="label-field">Celular (9 dígitos) *</label>
              <input
                type="text"
                required
                maxLength={9}
                inputMode="numeric"
                value={form.phone}
                onChange={(e) =>
                  setForm((f) => ({ ...f, phone: e.target.value.replace(/\D/g, '').slice(0, 9) }))
                }
                placeholder="987654321"
                className="input-field"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="label-field">Dirección de entrega *</label>
              <input
                type="text"
                required
                value={form.address}
                onChange={(e) => setForm((f) => ({ ...f, address: e.target.value }))}
                placeholder="Av. Arequipa 1234, Dpto 402"
                className="input-field"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="label-field">Referencia de ubicación</label>
              <input
                type="text"
                value={form.reference}
                onChange={(e) => setForm((f) => ({ ...f, reference: e.target.value }))}
                placeholder="Frente al parque, edificio verde"
                className="input-field"
              />
            </div>

            <div>
              <label className="label-field">Zona / Ruta</label>
              <input
                type="text"
                value={form.zone}
                onChange={(e) => setForm((f) => ({ ...f, zone: e.target.value }))}
                placeholder="Miraflores"
                className="input-field"
              />
            </div>

            <div>
              <label className="label-field">Orden en la ruta</label>
              <input
                type="number"
                min={0}
                value={form.route_order}
                onChange={(e) => setForm((f) => ({ ...f, route_order: e.target.value }))}
                className="input-field"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="label-field">Correo electrónico (opcional)</label>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
                placeholder="cliente@ejemplo.com"
                className="input-field"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="label-field">
                Observaciones / Alergias (visible en ruta de entregas)
              </label>
              <textarea
                rows={2}
                value={form.notes}
                onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
                placeholder="Ej. Sin ají, alérgico al maní, poco arroz..."
                className="input-field"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Guardando...' : editingClient ? 'Guardar cambios' : 'Crear cliente'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
