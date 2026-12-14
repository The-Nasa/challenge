import { useCallback, useEffect, useState } from 'react';
import { Users, Plus, Search, Unlock, Edit3, Power } from 'lucide-react';
import { authApi } from '../api/authApi';
import { USER_ROLES } from '../utils/constants';
import { formatDateTimePE, validateDni, validatePhone } from '../utils/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import EmptyState from '../components/EmptyState';
import { SkeletonTable } from '../components/Skeleton';

const EMPTY_USER = {
  full_name: '',
  dni: '',
  phone: '',
  email: '',
  password: '',
  role: 'organizador',
  is_active: true,
};

export default function AdminUsersPage() {
  const { user: currentUser } = useAuth();
  const toast = useToast();

  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');

  const [modal, setModal] = useState(null); // null | { mode: 'create'|'edit', target }
  const [form, setForm] = useState(EMPTY_USER);
  const [saving, setSaving] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const data = await authApi.listUsers({
        search: search.trim() || undefined,
        role: roleFilter || undefined,
      });
      setUsers(Array.isArray(data) ? data : []);
    } catch (err) {
      toast.error(err.detail || 'No se pudieron cargar los usuarios.');
    } finally {
      setLoading(false);
    }
  }, [search, roleFilter, toast]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const openCreate = () => {
    setForm(EMPTY_USER);
    setModal({ mode: 'create' });
  };

  const openEdit = (u) => {
    setForm({
      full_name: u.full_name,
      dni: u.dni,
      phone: u.phone,
      email: u.email,
      password: '',
      role: u.role,
      is_active: u.is_active,
    });
    setModal({ mode: 'edit', target: u });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (!validateDni(form.dni)) {
      toast.error('El DNI debe tener exactamente 8 dígitos.');
      return;
    }
    if (!validatePhone(form.phone)) {
      toast.error('El celular debe tener exactamente 9 dígitos.');
      return;
    }

    setSaving(true);
    try {
      if (modal.mode === 'create') {
        await authApi.createUser({
          ...form,
          full_name: form.full_name.trim(),
          email: form.email.trim().toLowerCase(),
        });
        toast.success('Usuario creado correctamente');
      } else {
        const payload = {
          full_name: form.full_name.trim(),
          dni: form.dni.trim(),
          phone: form.phone.trim(),
          email: form.email.trim().toLowerCase(),
          role: form.role,
          is_active: form.is_active,
        };
        if (form.password.trim()) {
          payload.password = form.password;
        }
        await authApi.updateUser(modal.target.id, payload);
        toast.success('Usuario actualizado');
      }
      setModal(null);
      loadUsers();
    } catch (err) {
      toast.error(err.detail || 'No se pudo guardar el usuario.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (u) => {
    try {
      await authApi.updateUser(u.id, { is_active: !u.is_active });
      toast.success(`Cuenta ${u.is_active ? 'desactivada' : 'activada'}`);
      loadUsers();
    } catch (err) {
      toast.error(err.detail || 'Operación no permitida.');
    }
  };

  const handleUnlock = async (u) => {
    try {
      await authApi.unlockUser(u.id);
      toast.success(`Cuenta de ${u.full_name} desbloqueada`);
      loadUsers();
    } catch (err) {
      toast.error(err.detail || 'No se pudo desbloquear la cuenta.');
    }
  };

  const isLocked = (u) =>
    Boolean(u.locked_until && new Date(u.locked_until).getTime() > Date.now());

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
            Administración de Identidad
          </p>
          <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">
            Gestión de Usuarios
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Crea organizadores, validadores o admins, controla accesos y desbloquea cuentas.
          </p>
        </div>

        <button type="button" onClick={openCreate} className="tw-btn-primary">
          <Plus className="w-4 h-4" />
          Nuevo usuario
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
            placeholder="Buscar por nombre, correo o DNI..."
            className="tw-input pl-10"
          />
        </div>
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="tw-input"
        >
          <option value="">Todos los roles</option>
          {USER_ROLES.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <SkeletonTable rows={6} />
      ) : users.length === 0 ? (
        <EmptyState icon={Users} title="No se encontraron usuarios" />
      ) : (
        <div className="tw-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-stone-50 border-b border-stone-200 text-xs uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Usuario</th>
                  <th className="px-4 py-3">DNI / Celular</th>
                  <th className="px-4 py-3">Rol</th>
                  <th className="px-4 py-3">Estado</th>
                  <th className="px-4 py-3 text-right">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {users.map((u) => {
                  const locked = isLocked(u);
                  return (
                    <tr key={u.id} className="hover:bg-stone-50/70">
                      <td className="px-4 py-3.5">
                        <p className="font-semibold text-slate-900">{u.full_name}</p>
                        <p className="text-xs text-slate-500">{u.email}</p>
                      </td>
                      <td className="px-4 py-3.5 font-mono text-xs text-slate-700">
                        <p>DNI: {u.dni}</p>
                        <p className="text-slate-500">Cel: {u.phone}</p>
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={u.role} />
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <StatusBadge status={u.is_active ? 'activo' : 'inactivo'} />
                          {locked && <StatusBadge status="bloqueado" />}
                        </div>
                        {locked && (
                          <p className="text-[11px] text-red-600 mt-1">
                            Hasta {formatDateTimePE(u.locked_until)}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex items-center justify-end gap-2">
                          {(locked || u.failed_login_attempts > 0) && (
                            <button
                              type="button"
                              onClick={() => handleUnlock(u)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-bold bg-amber-50 text-amber-800 border border-amber-300 hover:bg-amber-100"
                            >
                              <Unlock className="w-3.5 h-3.5" />
                              Desbloquear cuenta
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => openEdit(u)}
                            className="p-2 rounded-lg border border-stone-200 hover:bg-stone-100 text-slate-700"
                            title="Editar usuario"
                          >
                            <Edit3 className="w-4 h-4" />
                          </button>
                          {u.id !== currentUser?.id && (
                            <button
                              type="button"
                              onClick={() => handleToggleActive(u)}
                              className="p-2 rounded-lg border border-stone-200 hover:bg-stone-100 text-slate-700"
                              title={u.is_active ? 'Desactivar cuenta' : 'Activar cuenta'}
                            >
                              <Power className="w-4 h-4" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal
        open={Boolean(modal)}
        onClose={() => setModal(null)}
        title={modal?.mode === 'create' ? 'Crear usuario' : `Editar: ${modal?.target?.full_name}`}
        maxWidth="max-w-lg"
        footer={
          <>
            <button type="button" onClick={() => setModal(null)} className="tw-btn-secondary">
              Cancelar
            </button>
            <button type="submit" form="admin-user-form" disabled={saving} className="tw-btn-primary">
              {saving ? 'Guardando...' : 'Guardar'}
            </button>
          </>
        }
      >
        <form id="admin-user-form" onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="tw-label">Nombre completo *</label>
            <input
              type="text"
              required
              minLength={3}
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="tw-input"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="tw-label">DNI (8 dígitos) *</label>
              <input
                type="text"
                maxLength={8}
                required
                value={form.dni}
                onChange={(e) => setForm({ ...form, dni: e.target.value.replace(/\D/g, '').slice(0, 8) })}
                className="tw-input font-mono"
              />
            </div>
            <div>
              <label className="tw-label">Celular (9 dígitos) *</label>
              <input
                type="text"
                maxLength={9}
                required
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value.replace(/\D/g, '').slice(0, 9) })}
                className="tw-input font-mono"
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="tw-label">Correo *</label>
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="tw-input"
              />
            </div>
            <div>
              <label className="tw-label">Rol *</label>
              <select
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                className="tw-input"
              >
                {USER_ROLES.map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="tw-label">
              Contraseña {modal?.mode === 'create' ? '*' : '(dejar vacío para no cambiar)'}
            </label>
            <input
              type="password"
              required={modal?.mode === 'create'}
              minLength={modal?.mode === 'create' ? 8 : undefined}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              placeholder="Mínimo 8 caracteres (letras y números)"
              className="tw-input"
            />
          </div>
        </form>
      </Modal>
    </div>
  );
}
