import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Calendar,
  MapPin,
  Clock,
  Users,
  Minus,
  Plus,
  Tag,
  ShieldCheck,
  Ticket,
  AlertCircle,
} from 'lucide-react';
import { eventsApi } from '../api/eventsApi';
import { ticketsApi } from '../api/ticketsApi';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { getCategoryMeta } from '../utils/constants';
import { formatCurrency, formatDateTimePE, validateDni } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import CapacityBar from '../components/CapacityBar';
import ShareLinkButton from '../components/ShareLinkButton';

export default function EventDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, isAuthenticated } = useAuth();
  const toast = useToast();

  const [event, setEvent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [selectedZoneId, setSelectedZoneId] = useState(null);
  const [quantity, setQuantity] = useState(1);
  const [attendeeName, setAttendeeName] = useState('');
  const [attendeeDni, setAttendeeDni] = useState('');
  const [couponCode, setCouponCode] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const loadEvent = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await eventsApi.getPublicEvent(id);
      setEvent(data);
      const firstAvail =
        data.zones?.find((z) => z.available_capacity > 0) || data.zones?.[0] || null;
      setSelectedZoneId((prev) => prev || firstAvail?.id || null);
    } catch (err) {
      setError(err.detail || 'No encontramos este evento o ya no está disponible públicamente.');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadEvent();
  }, [loadEvent]);

  useEffect(() => {
    if (user) {
      setAttendeeName((prev) => prev || user.full_name || '');
      setAttendeeDni((prev) => prev || user.dni || '');
    }
  }, [user]);

  const selectedZone = useMemo(
    () => event?.zones?.find((z) => z.id === selectedZoneId) || null,
    [event, selectedZoneId]
  );

  const maxAllowedQty = selectedZone
    ? Math.max(0, Math.min(selectedZone.max_per_order, selectedZone.available_capacity))
    : 0;

  useEffect(() => {
    if (maxAllowedQty > 0 && quantity > maxAllowedQty) {
      setQuantity(maxAllowedQty);
    } else if (maxAllowedQty > 0 && quantity < 1) {
      setQuantity(1);
    }
  }, [maxAllowedQty, quantity]);

  const dniInvalid = attendeeDni.trim().length > 0 && !validateDni(attendeeDni);
  const canBuyRole = !isAuthenticated || ['comprador', 'organizador', 'admin'].includes(user?.role);

  const handleReserve = async (e) => {
    e.preventDefault();
    if (!isAuthenticated) {
      toast.info('Inicia sesión para reservar tus entradas');
      navigate('/login', { state: { from: `/eventos/${id}` } });
      return;
    }
    if (!canBuyRole) {
      toast.error('Tu rol actual no tiene permisos para comprar entradas.');
      return;
    }
    if (!selectedZone || selectedZone.available_capacity <= 0) {
      toast.error('Selecciona una zona con entradas disponibles.');
      return;
    }
    if (dniInvalid) {
      toast.error('El DNI del asistente debe tener exactamente 8 dígitos numéricos.');
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        event_id: event.id,
        zone_id: selectedZone.id,
        quantity,
        attendee_name: attendeeName.trim() || null,
        attendee_dni: attendeeDni.trim() || null,
        coupon_code: couponCode.trim() ? couponCode.trim().toUpperCase() : null,
      };
      const order = await ticketsApi.createOrder(payload);
      toast.success('¡Reserva creada! Tienes 15 minutos para completar tu pago.');
      navigate(`/checkout/${order.id}`);
    } catch (err) {
      toast.error(err.detail || 'No se pudo reservar las entradas.');
      loadEvent();
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="h-64 rounded-3xl bg-stone-200" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 h-80 rounded-2xl bg-stone-200" />
          <div className="h-80 rounded-2xl bg-stone-200" />
        </div>
      </div>
    );
  }

  if (error || !event) {
    return (
      <div className="max-w-lg mx-auto my-12 tw-card p-8 text-center">
        <AlertCircle className="w-12 h-12 text-rose-500 mx-auto mb-3" />
        <h2 className="text-xl font-display font-bold text-slate-900">Evento no disponible</h2>
        <p className="text-sm text-slate-600 mt-2">{error}</p>
        <Link to="/" className="tw-btn-dark mt-6">
          <ArrowLeft className="w-4 h-4" />
          Volver al catálogo
        </Link>
      </div>
    );
  }

  const catMeta = getCategoryMeta(event.category);
  const isEventSoldOut = event.status === 'agotado' || event.available_capacity <= 0;
  const estimatedSubtotal = selectedZone ? Number(selectedZone.price) * quantity : 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-3">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-sm font-semibold text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="w-4 h-4" />
          Volver al catálogo
        </Link>
        <ShareLinkButton eventId={event.id} eventTitle={event.title} />
      </div>

      {/* Hero Banner */}
      <section className="relative rounded-3xl overflow-hidden bg-obsidian-900 text-white shadow-elevated">
        {event.cover_image_url ? (
          <div className="relative h-64 sm:h-80">
            <img
              src={event.cover_image_url}
              alt={event.title}
              className="w-full h-full object-cover opacity-55"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-obsidian-900 via-obsidian-900/60 to-transparent" />
            <div className="absolute inset-x-0 bottom-0 p-6 sm:p-8">
              <div className="flex flex-wrap items-center gap-2 mb-3">
                <span className="px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wide bg-coral-600 text-white">
                  {catMeta.label}
                </span>
                <StatusBadge status={isEventSoldOut ? 'agotado' : event.status} />
              </div>
              <h1 className="text-2xl sm:text-4xl font-display font-bold tracking-tight">
                {event.title}
              </h1>
              <p className="text-sm text-slate-300 mt-1">Organiza: {event.organizer_name}</p>
            </div>
          </div>
        ) : (
          <div className={`p-8 sm:p-10 bg-gradient-to-br ${catMeta.gradient}`}>
            <div className="flex flex-wrap items-center gap-2 mb-3">
              <span className="px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wide bg-white/15 text-white">
                {catMeta.label}
              </span>
              <StatusBadge status={isEventSoldOut ? 'agotado' : event.status} />
            </div>
            <h1 className="text-2xl sm:text-4xl font-display font-bold tracking-tight">
              {event.title}
            </h1>
            <p className="text-sm text-white/80 mt-2">Organiza: {event.organizer_name}</p>
          </div>
        )}
      </section>

      {/* Main 2-column layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        {/* Left: Info & Zones */}
        <div className="lg:col-span-2 space-y-6">
          {/* Quick Logistics Card */}
          <div className="tw-card p-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-coral-50 text-coral-600 flex items-center justify-center shrink-0">
                <Calendar className="w-5 h-5" />
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Fecha y hora (Lima)
                </p>
                <p className="font-semibold text-slate-900 mt-0.5">
                  {formatDateTimePE(event.start_at)}
                </p>
                <p className="text-xs text-slate-500">Hasta {formatDateTimePE(event.end_at)}</p>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-stone-100 text-obsidian-900 flex items-center justify-center shrink-0">
                <MapPin className="w-5 h-5" />
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Recinto y ubicación
                </p>
                <p className="font-semibold text-slate-900 mt-0.5">{event.venue}</p>
                <p className="text-xs text-slate-500">
                  {event.address}, {event.city}
                </p>
              </div>
            </div>
          </div>

          {/* Description */}
          <div className="tw-card p-6">
            <h2 className="text-lg font-display font-bold text-slate-900 mb-2">Acerca del evento</h2>
            <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">
              {event.description}
            </p>
          </div>

          {/* Zones Selector */}
          <div className="tw-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-lg font-display font-bold text-slate-900">
                  Localidades y aforo en tiempo real
                </h2>
                <p className="text-xs text-slate-500">
                  Selecciona una zona para reservar tus entradas (bloqueo temporal de 15 minutos).
                </p>
              </div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-600">
                <Users className="w-4 h-4 text-coral-600" />
                <span>
                  {event.available_capacity} / {event.total_capacity} disponibles
                </span>
              </div>
            </div>

            <div className="space-y-3">
              {(event.zones || []).map((zone) => {
                const isSelected = zone.id === selectedZoneId;
                const zoneSoldOut = zone.available_capacity <= 0;
                return (
                  <button
                    key={zone.id}
                    type="button"
                    disabled={zoneSoldOut}
                    onClick={() => {
                      setSelectedZoneId(zone.id);
                      setQuantity(1);
                    }}
                    className={`w-full text-left p-4 rounded-2xl border-2 transition-all ${
                      zoneSoldOut
                        ? 'bg-stone-50 border-stone-200 opacity-65 cursor-not-allowed'
                        : isSelected
                        ? 'bg-coral-50/50 border-coral-600 shadow-sm'
                        : 'bg-white border-stone-200 hover:border-stone-400'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-3 mb-2.5">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-display font-bold text-base text-slate-900">
                            {zone.name}
                          </span>
                          {zoneSoldOut && <StatusBadge status="agotado" />}
                        </div>
                        <p className="text-xs text-slate-500 mt-0.5">
                          Máx. {zone.max_per_order} entradas por compra
                        </p>
                      </div>
                      <p className="tabular-price text-xl font-bold text-obsidian-900">
                        {formatCurrency(zone.price)}
                      </p>
                    </div>
                    <CapacityBar
                      available={zone.available_capacity}
                      total={zone.total_capacity}
                      compact
                    />
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right: Sticky Purchase / Reservation Card */}
        <aside className="tw-card p-6 lg:sticky lg:top-24 space-y-5">
          <div className="flex items-center justify-between border-b border-stone-100 pb-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                Paso 1 de 3
              </p>
              <h2 className="text-lg font-display font-bold text-slate-900">Reserva tus entradas</h2>
            </div>
            <div className="w-10 h-10 rounded-xl bg-obsidian-900 text-white flex items-center justify-center">
              <Ticket className="w-5 h-5" />
            </div>
          </div>

          {isEventSoldOut ? (
            <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm">
              <p className="font-bold">Aforo completo</p>
              <p className="mt-1 text-xs">
                Todas las entradas de este evento están agotadas o reservadas temporalmente. Vuelve
                a revisar en unos minutos si se liberan cupos.
              </p>
            </div>
          ) : (
            <form onSubmit={handleReserve} className="space-y-4">
              {selectedZone && (
                <div className="p-3.5 rounded-xl bg-stone-50 border border-stone-200 flex items-center justify-between">
                  <div>
                    <p className="text-xs text-slate-500">Zona seleccionada</p>
                    <p className="font-bold text-slate-900">{selectedZone.name}</p>
                  </div>
                  <p className="tabular-price font-bold text-slate-900">
                    {formatCurrency(selectedZone.price)}
                  </p>
                </div>
              )}

              {/* Quantity Stepper */}
              <div>
                <label className="tw-label">Cantidad de entradas</label>
                <div className="flex items-center justify-between gap-3 p-1.5 rounded-xl border border-stone-300 bg-white">
                  <button
                    type="button"
                    onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                    disabled={quantity <= 1}
                    aria-label="Disminuir cantidad"
                    className="w-11 h-11 rounded-lg bg-stone-100 hover:bg-stone-200 flex items-center justify-center disabled:opacity-40"
                  >
                    <Minus className="w-4 h-4" />
                  </button>
                  <span className="font-display font-bold text-xl tabular-nums">{quantity}</span>
                  <button
                    type="button"
                    onClick={() => setQuantity((q) => Math.min(maxAllowedQty, q + 1))}
                    disabled={quantity >= maxAllowedQty}
                    aria-label="Aumentar cantidad"
                    className="w-11 h-11 rounded-lg bg-stone-100 hover:bg-stone-200 flex items-center justify-center disabled:opacity-40"
                  >
                    <Plus className="w-4 h-4" />
                  </button>
                </div>
                {selectedZone && (
                  <p className="text-[11px] text-slate-500 mt-1">
                    Límite por orden: {maxAllowedQty}{' '}
                    {maxAllowedQty === 1 ? 'entrada' : 'entradas'}
                  </p>
                )}
              </div>

              {/* Attendee Info */}
              <div className="space-y-3 pt-1">
                <div>
                  <label htmlFor="attendee-name" className="tw-label">
                    Nombre del asistente
                  </label>
                  <input
                    id="attendee-name"
                    type="text"
                    value={attendeeName}
                    onChange={(e) => setAttendeeName(e.target.value)}
                    placeholder="Nombre y apellidos"
                    className="tw-input"
                  />
                </div>
                <div>
                  <label htmlFor="attendee-dni" className="tw-label">
                    DNI del asistente (8 dígitos)
                  </label>
                  <input
                    id="attendee-dni"
                    type="text"
                    inputMode="numeric"
                    maxLength={8}
                    value={attendeeDni}
                    onChange={(e) => setAttendeeDni(e.target.value.replace(/\D/g, '').slice(0, 8))}
                    placeholder="Ej. 74125896"
                    className={`tw-input font-mono ${dniInvalid ? 'border-red-500' : ''}`}
                  />
                  {dniInvalid && (
                    <p className="text-xs text-red-600 mt-1">El DNI debe tener 8 dígitos exactos.</p>
                  )}
                </div>
                <div>
                  <label htmlFor="coupon-input" className="tw-label">
                    Cupón promocional (opcional)
                  </label>
                  <div className="relative">
                    <Tag className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      id="coupon-input"
                      type="text"
                      value={couponCode}
                      onChange={(e) => setCouponCode(e.target.value.toUpperCase())}
                      placeholder="Ej. VERANO20"
                      className="tw-input pl-10 font-mono uppercase"
                    />
                  </div>
                </div>
              </div>

              {/* Subtotal Summary */}
              <div className="pt-3 border-t border-stone-200 flex items-center justify-between">
                <span className="text-sm font-semibold text-slate-600">Subtotal estimado</span>
                <span className="tabular-price text-2xl font-display font-bold text-slate-900">
                  {formatCurrency(estimatedSubtotal)}
                </span>
              </div>

              {!canBuyRole && (
                <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
                  Las cuentas con rol <strong>validador</strong> no pueden comprar entradas.
                </div>
              )}

              <button
                type="submit"
                disabled={submitting || !selectedZone || maxAllowedQty <= 0 || !canBuyRole}
                className="w-full tw-btn-primary text-base"
              >
                {submitting
                  ? 'Reservando cupos...'
                  : isAuthenticated
                  ? 'Reservar entradas ahora'
                  : 'Inicia sesión para comprar'}
              </button>

              <div className="flex items-start gap-2 text-xs text-slate-500 pt-1">
                <Clock className="w-4 h-4 text-coral-600 shrink-0 mt-0.5" />
                <span>
                  Tus cupos quedan reservados por <strong>15 minutos</strong> mientras completas el
                  pago.
                </span>
              </div>
              <div className="flex items-start gap-2 text-xs text-slate-500">
                <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                <span>Emisión inmediata de entradas QR y boleta PDF al confirmar tu pago.</span>
              </div>
            </form>
          )}
        </aside>
      </div>
    </div>
  );
}
