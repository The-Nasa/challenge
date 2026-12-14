import { useCallback, useEffect, useRef, useState } from 'react';
import {
  QrCode,
  CheckCircle2,
  XCircle,
  Camera,
  CameraOff,
  RefreshCw,
  Users,
  ScanLine,
  Clock,
  MapPin,
} from 'lucide-react';
import { eventsApi } from '../api/eventsApi';
import { ticketsApi } from '../api/ticketsApi';
import { useToast } from '../context/ToastContext';
import { formatDateTimePE } from '../utils/format';
import CapacityBar from '../components/CapacityBar';
import EmptyState from '../components/EmptyState';

export default function ValidatorPage() {
  const toast = useToast();
  const inputRef = useRef(null);
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const scanTimerRef = useRef(null);

  const [tab, setTab] = useState('scanner'); // 'scanner' | 'attendance'
  const [events, setEvents] = useState([]);
  const [selectedEventId, setSelectedEventId] = useState('');
  const [qrInput, setQrInput] = useState('');
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState(null); // CheckInResponse

  const [cameraActive, setCameraActive] = useState(false);
  const [cameraSupported] = useState(
    () => typeof window !== 'undefined' && 'BarcodeDetector' in window && Boolean(navigator.mediaDevices)
  );

  const [attendance, setAttendance] = useState(null);
  const [loadingAttendance, setLoadingAttendance] = useState(false);

  const loadEvents = useCallback(async () => {
    try {
      const data = await eventsApi.listEvents();
      const list = Array.isArray(data) ? data : [];
      setEvents(list);
      if (list.length > 0) {
        const preferred = list.find((e) => e.status === 'publicado' || e.status === 'agotado') || list[0];
        setSelectedEventId((prev) => prev || String(preferred.id));
      }
    } catch (err) {
      toast.error(err.detail || 'No se pudieron cargar los eventos activos.');
    }
  }, [toast]);

  const loadAttendance = useCallback(async (evId) => {
    if (!evId) return;
    setLoadingAttendance(true);
    try {
      const data = await ticketsApi.getEventAttendance(Number(evId));
      setAttendance(data);
    } catch (err) {
      toast.error(err.detail || 'No se pudo cargar la asistencia en vivo.');
    } finally {
      setLoadingAttendance(false);
    }
  }, [toast]);

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  useEffect(() => {
    if (selectedEventId) {
      loadAttendance(selectedEventId);
    }
  }, [selectedEventId, loadAttendance]);

  const stopCamera = useCallback(() => {
    if (scanTimerRef.current) {
      clearInterval(scanTimerRef.current);
      scanTimerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  }, []);

  useEffect(() => () => stopCamera(), [stopCamera]);

  const executeCheckin = useCallback(
    async (rawCode) => {
      const code = String(rawCode || '').trim().toUpperCase();
      if (code.length < 3) {
        toast.warning('Ingresa o escanea un código QR válido (ej. TW-XXXX-XXXX).');
        return;
      }

      setScanning(true);
      try {
        const data = await ticketsApi.checkinTicket({
          qr_code: code,
          event_id: selectedEventId ? Number(selectedEventId) : null,
        });
        setResult(data);
        setQrInput('');
        if (selectedEventId) loadAttendance(selectedEventId);
      } catch (err) {
        // Backend returns 404 or 409 with structured CheckInResponse inside err.data (or err.data.detail)
        const payload =
          err.data && typeof err.data === 'object'
            ? err.data.decision
              ? err.data
              : err.data.detail && typeof err.data.detail === 'object'
              ? err.data.detail
              : null
            : null;

        if (payload && payload.decision) {
          setResult(payload);
        } else {
          setResult({
            valid: false,
            decision: 'RECHAZADO',
            reason_code: 'INVALIDO',
            message: err.detail || 'RECHAZADO — Código QR inválido',
            first_checked_in_at: null,
            checked_in_by_name: null,
            ticket: null,
          });
        }
      } finally {
        setScanning(false);
      }
    },
    [selectedEventId, loadAttendance, toast]
  );

  const handleManualSubmit = (e) => {
    e.preventDefault();
    executeCheckin(qrInput);
  };

  const handleScanNext = () => {
    setResult(null);
    setQrInput('');
    setTimeout(() => inputRef.current?.focus(), 60);
  };

  const startCamera = async () => {
    if (!cameraSupported) {
      toast.info('Tu navegador no soporta escáner QR nativo; usa el campo de ingreso rápido.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
      });
      streamRef.current = stream;
      setCameraActive(true);
      setTimeout(async () => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play();
          const detector = new window.BarcodeDetector({ formats: ['qr_code'] });
          scanTimerRef.current = setInterval(async () => {
            if (!videoRef.current || scanning) return;
            try {
              const codes = await detector.detect(videoRef.current);
              if (codes.length > 0 && codes[0].rawValue) {
                const detected = codes[0].rawValue;
                stopCamera();
                setQrInput(detected);
                executeCheckin(detected);
              }
            } catch {
              // continue scanning frame
            }
          }, 450);
        }
      }, 100);
    } catch {
      toast.error('No se pudo acceder a la cámara. Verifica los permisos o usa ingreso manual.');
      stopCamera();
    }
  };

  const isValidResult = result?.valid === true || result?.decision === 'VALIDO';

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      {/* Header + Event Selector */}
      <div className="tw-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-2xl bg-obsidian-900 text-coral-400 flex items-center justify-center">
              <QrCode className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-display font-bold text-slate-900">
                Control de Acceso en Puerta
              </h1>
              <p className="text-xs text-slate-500">
                Validación QR en tiempo real • Prevención de reingreso
              </p>
            </div>
          </div>

          <div className="inline-flex p-1 rounded-xl bg-stone-100 border border-stone-200">
            <button
              type="button"
              onClick={() => setTab('scanner')}
              className={`px-3.5 py-2 rounded-lg text-xs font-bold min-h-[38px] transition-all ${
                tab === 'scanner' ? 'bg-obsidian-900 text-white' : 'text-slate-600'
              }`}
            >
              Escáner QR
            </button>
            <button
              type="button"
              onClick={() => {
                setTab('attendance');
                if (selectedEventId) loadAttendance(selectedEventId);
              }}
              className={`px-3.5 py-2 rounded-lg text-xs font-bold min-h-[38px] transition-all ${
                tab === 'attendance' ? 'bg-obsidian-900 text-white' : 'text-slate-600'
              }`}
            >
              Asistencia en Vivo
            </button>
          </div>
        </div>

        <div>
          <label htmlFor="validator-event" className="tw-label">
            Evento activo en puerta
          </label>
          <select
            id="validator-event"
            value={selectedEventId}
            onChange={(e) => {
              setSelectedEventId(e.target.value);
              setResult(null);
            }}
            className="tw-input font-semibold"
          >
            <option value="">Todos los eventos (sin filtro de evento)</option>
            {events.map((ev) => (
              <option key={ev.id} value={ev.id}>
                {ev.title} — {formatDateTimePE(ev.start_at)} ({ev.status})
              </option>
            ))}
          </select>
        </div>
      </div>

      {tab === 'scanner' ? (
        <div className="space-y-5">
          {/* FULL-EMPHASIS HIGH-CONTRAST VALIDATION BANNER (Gestalt Figure-Ground) */}
          {result && (
            <section
              role="alert"
              aria-live="assertive"
              className={`rounded-3xl p-6 sm:p-8 text-white shadow-elevated transition-all ${
                isValidResult
                  ? 'bg-[#059669] border-4 border-emerald-300'
                  : 'bg-[#DC2626] border-4 border-red-300'
              }`}
            >
              <div className="flex flex-col items-center text-center space-y-3">
                {isValidResult ? (
                  <CheckCircle2 className="w-16 h-16 text-white drop-shadow" />
                ) : (
                  <XCircle className="w-16 h-16 text-white drop-shadow" />
                )}

                <p className="font-mono text-xs uppercase tracking-[0.2em] bg-black/20 px-3 py-1 rounded-full">
                  {result.reason_code || (isValidResult ? 'INGRESO_REGISTRADO' : 'RECHAZADO')}
                </p>

                <h2 className="text-3xl sm:text-4xl font-display font-bold tracking-tight">
                  {isValidResult ? 'VÁLIDO' : 'RECHAZADO'}
                </h2>

                <p className="text-base sm:text-lg font-semibold text-white/95 max-w-lg">
                  {result.message}
                </p>

                {/* Duplicate entry first check-in metadata */}
                {!isValidResult && result.first_checked_in_at && (
                  <div className="w-full max-w-md rounded-2xl bg-black/25 p-4 text-sm space-y-1">
                    <div className="flex items-center justify-center gap-2 font-bold">
                      <Clock className="w-4 h-4" />
                      <span>Primer ingreso: {formatDateTimePE(result.first_checked_in_at, true)}</span>
                    </div>
                    {result.checked_in_by_name && (
                      <p className="text-xs text-white/85">
                        Validado por: {result.checked_in_by_name}
                      </p>
                    )}
                  </div>
                )}

                {/* Ticket Details Card */}
                {result.ticket && (
                  <div className="w-full max-w-md rounded-2xl bg-white/15 backdrop-blur p-4 text-left text-sm space-y-1.5 border border-white/20">
                    <div className="flex justify-between gap-2">
                      <span className="text-white/75">Asistente:</span>
                      <span className="font-bold text-right">{result.ticket.attendee_name}</span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-white/75">Zona:</span>
                      <span className="font-bold">{result.ticket.zone_name}</span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-white/75">Código:</span>
                      <span className="font-mono font-bold">{result.ticket.ticket_code}</span>
                    </div>
                  </div>
                )}

                <button
                  type="button"
                  onClick={handleScanNext}
                  className="w-full sm:w-auto min-w-[240px] min-h-[54px] px-6 mt-2 rounded-2xl bg-white text-slate-900 font-display font-bold text-base hover:bg-stone-100 active:scale-[0.98] transition-all shadow-md"
                >
                  Escanear siguiente
                </button>
              </div>
            </section>
          )}

          {/* Fast Input + Camera Card (Fitts's Law: >= 52px controls) */}
          <div className="tw-card p-6 space-y-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="font-display font-bold text-lg text-slate-900 flex items-center gap-2">
                <ScanLine className="w-5 h-5 text-coral-600" />
                Escanear o ingresar código QR
              </h2>
              <button
                type="button"
                onClick={cameraActive ? stopCamera : startCamera}
                className={`inline-flex items-center gap-1.5 min-h-[42px] px-3.5 rounded-xl text-xs font-bold border transition-colors ${
                  cameraActive
                    ? 'bg-red-50 text-red-700 border-red-200'
                    : 'bg-stone-100 text-slate-800 border-stone-200 hover:bg-stone-200'
                }`}
              >
                {cameraActive ? <CameraOff className="w-4 h-4" /> : <Camera className="w-4 h-4" />}
                <span>{cameraActive ? 'Detener cámara' : 'Usar cámara'}</span>
              </button>
            </div>

            {cameraActive && (
              <div className="relative rounded-2xl overflow-hidden bg-black aspect-video max-h-72 flex items-center justify-center">
                <video ref={videoRef} className="w-full h-full object-cover" muted playsInline />
                <div className="absolute inset-8 border-2 border-coral-400 rounded-2xl pointer-events-none" />
                <span className="absolute bottom-3 px-3 py-1 rounded-full bg-black/70 text-white text-xs font-semibold">
                  Apunta al código QR del asistente...
                </span>
              </div>
            )}

            <form onSubmit={handleManualSubmit} className="space-y-3">
              <input
                ref={inputRef}
                type="text"
                value={qrInput}
                onChange={(e) => setQrInput(e.target.value.toUpperCase())}
                placeholder="Ej. TW-A1B2C3D4-E5F6"
                autoComplete="off"
                autoFocus
                className="w-full min-h-[56px] px-4 rounded-2xl border-2 border-stone-300 focus:border-coral-600 focus:ring-2 focus:ring-coral-500/20 font-mono text-lg font-bold tracking-wider uppercase text-center bg-stone-50 focus:bg-white transition-all outline-none"
              />
              <button
                type="submit"
                disabled={scanning || qrInput.trim().length < 3}
                className="w-full min-h-[56px] rounded-2xl bg-coral-600 hover:bg-coral-700 text-white font-display font-bold text-lg shadow-sm active:scale-[0.99] transition-all disabled:opacity-50"
              >
                {scanning ? 'Verificando código...' : 'VALIDAR INGRESO'}
              </button>
            </form>
          </div>
        </div>
      ) : (
        /* Live Attendance Panel (RF-22) */
        <div className="space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="font-display font-bold text-lg text-slate-900">
              Asistencia en vivo del evento
            </h2>
            <button
              type="button"
              onClick={() => selectedEventId && loadAttendance(selectedEventId)}
              disabled={loadingAttendance || !selectedEventId}
              className="tw-btn-secondary text-xs"
            >
              <RefreshCw className={`w-4 h-4 ${loadingAttendance ? 'animate-spin' : ''}`} />
              Actualizar
            </button>
          </div>

          {!selectedEventId ? (
            <EmptyState
              icon={MapPin}
              title="Selecciona un evento"
              description="Elige un evento en el selector superior para ver las métricas de ocupación en puerta."
            />
          ) : !attendance ? (
            <div className="tw-card p-8 text-center text-sm text-slate-500">
              Cargando estadísticas de asistencia...
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="tw-card p-4">
                  <p className="text-xs text-slate-500 font-semibold">Vendidas activas</p>
                  <p className="font-display font-bold text-2xl tabular-nums text-slate-900 mt-1">
                    {attendance.sold_tickets ?? 0}
                  </p>
                </div>
                <div className="tw-card p-4">
                  <p className="text-xs text-emerald-700 font-semibold">Ingresaron</p>
                  <p className="font-display font-bold text-2xl tabular-nums text-emerald-700 mt-1">
                    {attendance.checked_in_tickets ?? 0}
                  </p>
                </div>
                <div className="tw-card p-4">
                  <p className="text-xs text-amber-700 font-semibold">Pendientes</p>
                  <p className="font-display font-bold text-2xl tabular-nums text-amber-700 mt-1">
                    {attendance.pending_checkin_tickets ?? 0}
                  </p>
                </div>
                <div className="tw-card p-4">
                  <p className="text-xs text-coral-700 font-semibold">% Asistencia</p>
                  <p className="font-display font-bold text-2xl tabular-nums text-coral-600 mt-1">
                    {Number(attendance.attendance_pct ?? 0).toFixed(1)}%
                  </p>
                </div>
              </div>

              {/* By Zone Occupancy */}
              <div className="tw-card p-5 space-y-4">
                <h3 className="font-display font-bold text-base text-slate-900 flex items-center gap-2">
                  <Users className="w-4 h-4 text-coral-600" />
                  Ocupación por zona
                </h3>
                {(attendance.by_zone || []).length === 0 ? (
                  <p className="text-sm text-slate-500">Aún no hay entradas vendidas en este evento.</p>
                ) : (
                  <div className="space-y-4">
                    {attendance.by_zone.map((z) => (
                      <div key={z.zone_id || z.zone_name} className="space-y-1">
                        <div className="flex justify-between text-sm font-semibold">
                          <span>{z.zone_name}</span>
                          <span className="font-mono text-xs text-slate-500">
                            {z.checked_in} / {z.sold}
                          </span>
                        </div>
                        <CapacityBar
                          occupied={z.checked_in}
                          total={z.sold}
                          mode="attendance"
                          compact
                        />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Recent Check-ins */}
              <div className="tw-card p-5 space-y-3">
                <h3 className="font-display font-bold text-base text-slate-900">
                  Últimos ingresos registrados
                </h3>
                {(attendance.recent_checkins || []).length === 0 ? (
                  <p className="text-sm text-slate-500">Todavía no se registran check-ins.</p>
                ) : (
                  <div className="divide-y divide-stone-100">
                    {attendance.recent_checkins.map((item, idx) => (
                      <div key={idx} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-sm">
                        <div>
                          <p className="font-semibold text-slate-900">{item.attendee_name}</p>
                          <p className="text-xs text-slate-500">
                            {item.zone_name} •{' '}
                            <span className="font-mono">{item.ticket_code}</span>
                          </p>
                        </div>
                        <div className="text-right text-xs">
                          <p className="font-mono font-semibold text-emerald-700">
                            {formatDateTimePE(item.checked_in_at, true)}
                          </p>
                          {item.validator_name && (
                            <p className="text-slate-400">Por {item.validator_name}</p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
