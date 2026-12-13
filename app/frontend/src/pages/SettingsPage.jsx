import { useCallback, useEffect, useState } from 'react';
import {
  Building2,
  Database,
  Download,
  History,
  Play,
  Save,
  Upload,
  UtensilsCrossed,
} from 'lucide-react';
import { api } from '../api/client';
import {
  AUDIT_ACTION_LABELS,
  ENTITY_TYPE_LABELS,
  NON_DELIVERY_POLICY_LABELS,
  formatBytes,
  formatDateTime,
} from '../utils/format';
import { useToast } from '../components/Toast';

export default function SettingsPage() {
  const toast = useToast();
  const [tab, setTab] = useState('business'); // business | audit | backups

  // Business settings
  const [bizForm, setBizForm] = useState({
    business_name: '',
    ruc: '',
    phone: '',
    address: '',
    default_non_delivery_policy: 'reponer',
    logo_url: null,
  });
  const [logoVersion, setLogoVersion] = useState(Date.now());
  const [logoError, setLogoError] = useState(false);
  const [savingBiz, setSavingBiz] = useState(false);
  const [uploadingLogo, setUploadingLogo] = useState(false);

  // Audit logs
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditFilters, setAuditFilters] = useState({
    entity_type: '',
    date_from: '',
    date_to: '',
    limit: 100,
  });

  // Backups
  const [backupsData, setBackupsData] = useState(null);
  const [backupsLoading, setBackupsLoading] = useState(false);
  const [runningBackup, setRunningBackup] = useState(false);

  const loadBusiness = useCallback(async () => {
    try {
      const data = await api.get('/api/v1/business');
      setBizForm({
        business_name: data.business_name || '',
        ruc: data.ruc || '',
        phone: data.phone || '',
        address: data.address || '',
        default_non_delivery_policy: data.default_non_delivery_policy || 'reponer',
        logo_url: data.logo_url || null,
      });
      setLogoError(false);
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar la configuración del negocio.');
    }
  }, [toast]);

  const loadAudit = useCallback(async () => {
    setAuditLoading(true);
    try {
      const data = await api.get('/api/v1/audit-logs', {
        entity_type: auditFilters.entity_type || undefined,
        date_from: auditFilters.date_from || undefined,
        date_to: auditFilters.date_to || undefined,
        limit: auditFilters.limit,
      });
      setAuditLogs(Array.isArray(data) ? data : []);
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar el registro de auditoría.');
    } finally {
      setAuditLoading(false);
    }
  }, [auditFilters, toast]);

  const loadBackups = useCallback(async () => {
    setBackupsLoading(true);
    try {
      const data = await api.get('/api/v1/backups');
      setBackupsData(data);
    } catch (err) {
      toast.error(err.message || 'No se pudo cargar la lista de respaldos.');
    } finally {
      setBackupsLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    if (tab === 'business') loadBusiness();
    if (tab === 'audit') loadAudit();
    if (tab === 'backups') loadBackups();
  }, [tab, loadBusiness, loadAudit, loadBackups]);

  const submitBusiness = async (e) => {
    e.preventDefault();
    if (bizForm.ruc.trim() && !/^\d{11}$/.test(bizForm.ruc.trim())) {
      toast.error('El RUC debe tener exactamente 11 dígitos numéricos (o dejarse vacío).');
      return;
    }
    setSavingBiz(true);
    try {
      const updated = await api.put('/api/v1/business', {
        business_name: bizForm.business_name.trim(),
        ruc: bizForm.ruc.trim() || null,
        phone: bizForm.phone.trim(),
        address: bizForm.address.trim(),
        default_non_delivery_policy: bizForm.default_non_delivery_policy,
      });
      setBizForm((prev) => ({ ...prev, ...updated }));
      window.dispatchEvent(new Event('business:updated'));
      toast.success('Datos del negocio actualizados.');
    } catch (err) {
      toast.error(err.message || 'No se pudo guardar la configuración.');
    } finally {
      setSavingBiz(false);
    }
  };

  const handleLogoUpload = async (file) => {
    if (!file) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      toast.error('Solo se permiten imágenes JPG, PNG o WEBP.');
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      toast.error('El logo no puede superar los 2 MB.');
      return;
    }
    setUploadingLogo(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await api.upload('/api/v1/business/logo', fd);
      setBizForm((prev) => ({ ...prev, logo_url: res?.logo_url || '/api/v1/business/logo' }));
      setLogoError(false);
      setLogoVersion(Date.now());
      window.dispatchEvent(new Event('business:updated'));
      toast.success('Logo actualizado correctamente.');
    } catch (err) {
      toast.error(err.message || 'Error al subir el logo.');
    } finally {
      setUploadingLogo(false);
    }
  };

  const handleRunBackup = async () => {
    setRunningBackup(true);
    try {
      const res = await api.post('/api/v1/backups/run', {});
      toast.success(`Respaldo creado: ${res?.filename || 'exitoso'}.`);
      await loadBackups();
    } catch (err) {
      toast.error(err.message || 'No se pudo ejecutar el respaldo.');
    } finally {
      setRunningBackup(false);
    }
  };

  const downloadBackup = async (filename) => {
    try {
      await api.downloadFile(`/api/v1/backups/${encodeURIComponent(filename)}/download`, {
        fallbackFilename: filename,
      });
      toast.success(`Descargando ${filename}...`);
    } catch (err) {
      toast.error(err.message || 'No se pudo descargar el respaldo.');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
          Configuración, Auditoría y Backups
        </h1>
        <p className="text-sm text-slate-500">
          Datos del negocio para recibos PDF, historial de auditoría y copias de seguridad
        </p>
      </div>

      {/* Tabs */}
      <div className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
        <button
          type="button"
          onClick={() => setTab('business')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            tab === 'business' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <Building2 className="h-4 w-4" />
          Datos del negocio
        </button>
        <button
          type="button"
          onClick={() => setTab('audit')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            tab === 'audit' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <History className="h-4 w-4" />
          Auditoría
        </button>
        <button
          type="button"
          onClick={() => setTab('backups')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            tab === 'backups' ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
          }`}
        >
          <Database className="h-4 w-4" />
          Copias de seguridad
        </button>
      </div>

      {/* TAB 1: BUSINESS (RF-49, RF-38) */}
      {tab === 'business' && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <form onSubmit={submitBusiness} className="card space-y-4 p-5 lg:col-span-8">
            <h2 className="text-base font-bold text-slate-900">Información general y recibos</h2>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="label-field">Nombre del negocio *</label>
                <input
                  type="text"
                  required
                  value={bizForm.business_name}
                  onChange={(e) => setBizForm((f) => ({ ...f, business_name: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">RUC (11 dígitos, opcional)</label>
                <input
                  type="text"
                  maxLength={11}
                  inputMode="numeric"
                  value={bizForm.ruc}
                  onChange={(e) =>
                    setBizForm((f) => ({
                      ...f,
                      ruc: e.target.value.replace(/\D/g, '').slice(0, 11),
                    }))
                  }
                  placeholder="20123456789"
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Teléfono / WhatsApp del negocio</label>
                <input
                  type="text"
                  value={bizForm.phone}
                  onChange={(e) => setBizForm((f) => ({ ...f, phone: e.target.value }))}
                  placeholder="987654321"
                  className="input-field"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="label-field">Dirección física</label>
                <input
                  type="text"
                  value={bizForm.address}
                  onChange={(e) => setBizForm((f) => ({ ...f, address: e.target.value }))}
                  placeholder="Av. Principal 123, Lima"
                  className="input-field"
                />
              </div>
            </div>

            <div className="border-t border-slate-100 pt-4">
              <label className="label-field">
                Política por defecto ante entregas no realizadas (RF-38)
              </label>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {['reponer', 'descontar'].map((pol) => (
                  <label
                    key={pol}
                    className={`flex cursor-pointer items-start gap-2.5 rounded-xl border p-3.5 transition ${
                      bizForm.default_non_delivery_policy === pol
                        ? 'border-brand-500 bg-brand-50/50'
                        : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <input
                      type="radio"
                      name="default_policy"
                      checked={bizForm.default_non_delivery_policy === pol}
                      onChange={() =>
                        setBizForm((f) => ({ ...f, default_non_delivery_policy: pol }))
                      }
                      className="mt-0.5 text-brand-600"
                    />
                    <div>
                      <p className="text-xs font-bold text-slate-900">
                        {NON_DELIVERY_POLICY_LABELS[pol]}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {pol === 'reponer'
                          ? 'Extiende el vencimiento de la suscripción 1 día de servicio.'
                          : 'Acredita la tarifa diaria al saldo a favor del cliente.'}
                      </p>
                    </div>
                  </label>
                ))}
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button type="submit" disabled={savingBiz} className="btn-primary">
                <Save className="h-4 w-4" />
                {savingBiz ? 'Guardando...' : 'Guardar configuración'}
              </button>
            </div>
          </form>

          {/* Logo Card */}
          <div className="card flex flex-col items-center justify-center p-6 text-center lg:col-span-4">
            <h2 className="mb-4 text-base font-bold text-slate-900">Logo del negocio</h2>
            <div className="mb-4 flex h-32 w-32 items-center justify-center overflow-hidden rounded-3xl border border-slate-200 bg-slate-50 shadow-inner">
              {bizForm.logo_url && !logoError ? (
                <img
                  src={`${bizForm.logo_url}?v=${logoVersion}`}
                  alt="Logo del negocio"
                  onError={() => setLogoError(true)}
                  className="h-full w-full object-cover"
                />
              ) : (
                <UtensilsCrossed className="h-12 w-12 text-slate-300" />
              )}
            </div>
            <p className="mb-4 text-xs text-slate-500">
              Se muestra en el sistema, en el menú público (/menu-hoy) y en los recibos PDF. Formatos
              JPG, PNG o WEBP (máx. 2 MB).
            </p>
            <label className="btn-secondary cursor-pointer">
              <Upload className="h-4 w-4" />
              {uploadingLogo ? 'Subiendo...' : 'Subir / cambiar logo'}
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                disabled={uploadingLogo}
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleLogoUpload(f);
                  e.target.value = '';
                }}
              />
            </label>
          </div>
        </div>
      )}

      {/* TAB 2: AUDIT LOGS (RF-50) */}
      {tab === 'audit' && (
        <div className="space-y-4">
          <div className="card p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="label-field">Entidad</label>
                <select
                  value={auditFilters.entity_type}
                  onChange={(e) =>
                    setAuditFilters((f) => ({ ...f, entity_type: e.target.value }))
                  }
                  className="input-field"
                >
                  <option value="">Todas</option>
                  {Object.entries(ENTITY_TYPE_LABELS).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label-field">Desde</label>
                <input
                  type="date"
                  value={auditFilters.date_from}
                  onChange={(e) => setAuditFilters((f) => ({ ...f, date_from: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-field">Hasta</label>
                <input
                  type="date"
                  value={auditFilters.date_to}
                  onChange={(e) => setAuditFilters((f) => ({ ...f, date_to: e.target.value }))}
                  className="input-field"
                />
              </div>
              <div className="flex items-end">
                <button type="button" onClick={loadAudit} className="btn-primary w-full">
                  Consultar auditoría
                </button>
              </div>
            </div>
          </div>

          <div className="card overflow-hidden">
            {auditLoading ? (
              <div className="p-8 text-center text-sm text-slate-500">Cargando auditoría...</div>
            ) : auditLogs.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">
                No hay eventos de auditoría con los filtros seleccionados.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Fecha / Hora</th>
                      <th className="px-4 py-3">Usuario</th>
                      <th className="px-4 py-3">Entidad</th>
                      <th className="px-4 py-3">Acción</th>
                      <th className="px-4 py-3">Detalles</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {auditLogs.map((log) => (
                      <tr key={log.id} className="hover:bg-slate-50/70">
                        <td className="whitespace-nowrap px-4 py-3 font-semibold text-slate-700">
                          {formatDateTime(log.created_at)}
                        </td>
                        <td className="px-4 py-3 text-slate-700">{log.user_email}</td>
                        <td className="whitespace-nowrap px-4 py-3">
                          <span className="font-bold text-slate-800">
                            {ENTITY_TYPE_LABELS[log.entity_type] || log.entity_type}
                          </span>
                          {log.entity_id ? ` #${log.entity_id}` : ''}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3">
                          <span className="rounded-lg bg-slate-100 px-2 py-0.5 font-bold text-slate-700">
                            {AUDIT_ACTION_LABELS[log.action] || log.action}
                          </span>
                        </td>
                        <td className="max-w-md break-words px-4 py-3 font-mono text-[11px] text-slate-600">
                          {typeof log.details === 'object' && log.details !== null
                            ? JSON.stringify(log.details)
                            : log.details_json || '—'}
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

      {/* TAB 3: BACKUPS (RF-51) */}
      {tab === 'backups' && (
        <div className="space-y-4">
          <div className="card flex flex-wrap items-center justify-between gap-4 p-5">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Copias de seguridad automáticas diarias
              </h2>
              <p className="mt-1 text-xs text-slate-600">
                Estado:{' '}
                <strong className="text-emerald-700">
                  {backupsData?.backup_enabled ? 'Habilitado' : 'Deshabilitado'}
                </strong>{' '}
                • Retención: <strong>{backupsData?.retention_days ?? 14} días</strong> • Ejecución
                programada: <strong>02:00 (America/Lima)</strong>
              </p>
            </div>
            <button
              type="button"
              disabled={runningBackup}
              onClick={handleRunBackup}
              className="btn-primary"
            >
              <Play className="h-4 w-4" />
              {runningBackup ? 'Ejecutando respaldo...' : 'Ejecutar respaldo ahora'}
            </button>
          </div>

          <div className="card overflow-hidden">
            {backupsLoading ? (
              <div className="p-8 text-center text-sm text-slate-500">Cargando respaldos...</div>
            ) : (backupsData?.backups || []).length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">
                Aún no hay archivos de respaldo disponibles.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-100 bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Archivo</th>
                      <th className="px-4 py-3">Tamaño</th>
                      <th className="px-4 py-3">Fecha de creación</th>
                      <th className="px-4 py-3 text-right">Descargar</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {backupsData.backups.map((b) => (
                      <tr key={b.filename} className="hover:bg-slate-50/70">
                        <td className="px-4 py-3 font-mono text-xs font-bold text-slate-800">
                          {b.filename}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                          {formatBytes(b.size_bytes)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                          {formatDateTime(b.created_at)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => downloadBackup(b.filename)}
                            className="btn-secondary py-1.5 text-xs"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Descargar .db
                          </button>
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
    </div>
  );
}
