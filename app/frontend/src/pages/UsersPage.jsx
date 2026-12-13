import { useCallback, useEffect, useState } from 'react';
import { Edit2, Plus, Power, ShieldCheck, Unlock } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { formatDateTime } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

export default function UsersPage() {
  const { user: currentUser } = useAuth();
  const toast = useToast();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    role: 'operador',
  });
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get('/api/v1/users');
      setUsers(Array.isArray(data) ? data : []);
    } catch (err) {
      toast.error(err.message || 'Error al cargar usuarios.');
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const openCreate = () => {
    setEditing(null);
    setForm({ full_name: '', email: '', password: '', role: 'operador' });
    setFormError('');
    setModalOpen(true);
  };

  const openEdit = (u) => {
    setEditing(u);
    setForm({
      full_name: u.full_name || '',
      email: u.email || '',
      password: '',
      role: u.role || 'operador',
    });
    setFormError('');
    setModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');
    if (!editing && form.password.length < 8) {
      setFormError('La contraseña debe tener al menos 8 caracteres.');
      return;
    }
    if (editing && form.password && form.password.length < 8) {
      setFormError('La nueva contraseña debe tener al menos 8 caracteres.');
      return;
    }

    setSaving(true);
    try {
      if (editing) {
        const payload = {
          full_name: form.full_name.trim(),
          email: form.email.trim().toLowerCase(),
          role: form.role,
        };
        if (form.password) payload.password = form.password;
        await api.put(`/api/v1/users/${editing.id}`, payload);
        toast.success('Usuario actualizado correctamente.');
      } else {
        await api.post('/api/v1/users', {
          full_name: form.full_name.trim(),
          email: form.email.trim().toLowerCase(),
          password: form.password,
          role: form.role,
        });
        toast.success('Usuario creado correctamente.');
      }
      setModalOpen(false);
      await loadUsers();
    } catch (err) {
      setFormError(err.message || 'No se pudo guardar el usuario.');
    } finally {
      setSaving(false);
    }
  };

  const toggleStatus = async (u) => {
    const next = !u.is_active;
    if (
      !window.confirm(
        `¿Deseas ${next ? 'activar' : 'desactivar'} al usuario "${u.full_name}"?`
      )
    ) {
      return;
    }
    try {
      await api.patch(`/api/v1/users/${u.id}/status`, { is_active: next });
      toast.success(`Usuario ${next ? 'activado' : 'desactivado'}.`);
      await loadUsers();
    } catch (err) {
      toast.error(err.message || 'No se pudo cambiar el estado.');
    }
  };

  const unlockUser = async (u) => {
    try {
      await api.put(`/api/v1/users/${u.id}`, { unlock: true });
      toast.success(`Cuenta de ${u.full_name} desbloqueada.`);
      await loadUsers();
    } catch (err) {
      toast.error(err.message || 'No se pudo desbloquear la cuenta.');
    }
  };

  const isLocked = (u) => u.locked_until && new Date(u.locked_until) > new Date();

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
            Usuarios y Roles
          </h1>
          <p className="text-sm text-slate-500">
            Administra cuentas de administradores y operadores de entregas (RF-04, RF-05)
          </p>
        </div>
        <button type="button" onClick={openCreate} className="btn-primary">
          <Plus className="h-4 w-4" />
          Nuevo usuario
        </button>
      </div>

      <div className="card overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Cargando usuarios...</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Usuario</th>
                  <th className="px-4 py-3">Rol</th>
                  <th className="px-4 py-3">Estado</th>
                  <th className="px-4 py-3">Creado</th>
                  <th className="px-4 py-3 text-right">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => {
                  const locked = isLocked(u);
                  const isSelf = currentUser?.id === u.id;
                  return (
                    <tr key={u.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <p className="font-bold text-slate-900">
                          {u.full_name}
                          {isSelf && (
                            <span className="ml-2 rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold text-slate-500">
                              Tú
                            </span>
                          )}
                        </p>
                        <p className="text-xs text-slate-500">{u.email}</p>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={u.role} size="xs" />
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <StatusBadge
                            status={u.is_active ? 'activo' : 'inactivo'}
                            label={u.is_active ? 'Activo' : 'Inactivo'}
                            size="xs"
                          />
                          {locked && <StatusBadge status="bloqueado" size="xs" />}
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                        {formatDateTime(u.created_at)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          {locked && (
                            <button
                              type="button"
                              onClick={() => unlockUser(u)}
                              className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                              title="Desbloquear cuenta"
                            >
                              <Unlock className="inline h-3.5 w-3.5 mr-1" />
                              Desbloquear
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => openEdit(u)}
                            className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100"
                            title="Editar"
                          >
                            <Edit2 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            disabled={isSelf}
                            onClick={() => toggleStatus(u)}
                            className={`rounded-lg border p-1.5 disabled:cursor-not-allowed disabled:opacity-40 ${
                              u.is_active
                                ? 'border-rose-200 text-rose-600 hover:bg-rose-50'
                                : 'border-emerald-200 text-emerald-600 hover:bg-emerald-50'
                            }`}
                            title={
                              isSelf
                                ? 'No puedes desactivar tu propia cuenta'
                                : u.is_active
                                  ? 'Desactivar usuario'
                                  : 'Activar usuario'
                            }
                          >
                            <Power className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal Usuario */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? 'Editar usuario' : 'Crear nuevo usuario'}
        subtitle="Los operadores solo acceden a Entregas, consulta de Clientes y Menú"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {formError}
            </div>
          )}

          <div>
            <label className="label-field">Nombre completo *</label>
            <input
              type="text"
              required
              value={form.full_name}
              onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))}
              placeholder="Ej. Carlos Repartidor"
              className="input-field"
            />
          </div>

          <div>
            <label className="label-field">Correo electrónico *</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
              placeholder="operador@pension.local"
              className="input-field"
            />
          </div>

          <div>
            <label className="label-field">
              {editing ? 'Nueva contraseña (dejar vacío para no cambiar)' : 'Contraseña (mín. 8 caracteres) *'}
            </label>
            <input
              type="password"
              required={!editing}
              minLength={editing ? undefined : 8}
              value={form.password}
              onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
              placeholder="••••••••"
              className="input-field"
            />
          </div>

          <div>
            <label className="label-field">Rol *</label>
            <select
              value={form.role}
              onChange={(e) => setForm((f) => ({ ...f, role: e.target.value }))}
              className="input-field"
            >
              <option value="operador">Operador (Entregas + consulta clientes/menú)</option>
              <option value="admin">Administrador (Acceso completo)</option>
            </select>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              <ShieldCheck className="h-4 w-4" />
              {saving ? 'Guardando...' : editing ? 'Guardar cambios' : 'Crear usuario'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
