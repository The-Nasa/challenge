import { useCallback, useEffect, useState } from 'react';
import { ShieldCheck, RefreshCw } from 'lucide-react';
import { authApi } from '../api/authApi';
import { useToast } from '../context/ToastContext';
import { formatDateTimePE } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import { SkeletonTable } from '../components/Skeleton';

const SERVICES = [
  'auth-service',
  'events-service',
  'tickets-service',
  'payments-analytics-service',
];

export default function AdminAuditPage() {
  const toast = useToast();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  const [serviceName, setServiceName] = useState('');
  const [action, setAction] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const loadLogs = useCallback(async () => {
    setLoading(true);
    try {
      const data = await authApi.listAuditLogs({
        service_name: serviceName || undefined,
        action: action.trim() || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        limit: 100,
      });
      setLogs(Array.isArray(data) ? data : []);
    } catch (err) {
      toast.error(err.detail || 'No se pudieron cargar los registros de auditoría.');
    } finally {
      setLoading(false);
    }
  }, [serviceName, action, dateFrom, dateTo, toast]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-coral-600 font-semibold">
            Trazabilidad Multi-Microservicio
          </p>
          <h1 className="text-3xl font-display font-bold text-slate-900 mt-0.5">
            Auditoría Transversal
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Registro inmutable de inicios de sesión, eventos, check-ins, pagos y reembolsos.
          </p>
        </div>

        <button type="button" onClick={loadLogs} className="tw-btn-secondary">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Actualizar
        </button>
      </div>

      {/* Filters */}
      <div className="tw-card p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <select
          value={serviceName}
          onChange={(e) => setServiceName(e.target.value)}
          className="tw-input"
        >
          <option value="">Todos los microservicios</option>
          {SERVICES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>

        <input
          type="text"
          value={action}
          onChange={(e) => setAction(e.target.value.toUpperCase())}
          placeholder="Acción (ej. PAYMENT_REFUNDED)"
          className="tw-input font-mono text-xs"
        />

        <input
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          className="tw-input"
        />

        <input
          type="date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
          className="tw-input"
        />
      </div>

      {loading ? (
        <SkeletonTable rows={8} />
      ) : logs.length === 0 ? (
        <EmptyState
          icon={ShieldCheck}
          title="Sin registros de auditoría"
          description="No existen eventos auditados para los filtros seleccionados."
        />
      ) : (
        <div className="tw-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-stone-50 border-b border-stone-200 text-xs uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Fecha (Lima)</th>
                  <th className="px-4 py-3">Microservicio</th>
                  <th className="px-4 py-3">Acción / Entidad</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Detalle</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-stone-50/70">
                    <td className="px-4 py-3 font-mono text-xs text-slate-600 whitespace-nowrap">
                      {formatDateTimePE(log.created_at, true)}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="font-mono text-xs font-semibold px-2.5 py-1 rounded-lg bg-stone-100 text-slate-800">
                        {log.service_name}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs font-bold text-obsidian-900">{log.action}</p>
                      <p className="text-xs text-slate-500">
                        {log.entity_type} {log.entity_id ? `#${log.entity_id}` : ''}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="text-xs font-semibold text-slate-800">
                        {log.actor_email || 'Sistema'}
                      </p>
                      {log.actor_role && <StatusBadge status={log.actor_role} className="mt-1" />}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 max-w-md break-words">
                      {log.details || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
