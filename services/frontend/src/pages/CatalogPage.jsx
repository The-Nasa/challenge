import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Search,
  MapPin,
  Calendar,
  SlidersHorizontal,
  X,
  ArrowRight,
  Ticket,
  Sparkles,
} from 'lucide-react';
import { eventsApi } from '../api/eventsApi';
import { EVENT_CATEGORIES, getCategoryMeta } from '../utils/constants';
import { formatCurrency, formatDateTimePE } from '../utils/format';
import StatusBadge from '../components/StatusBadge';
import CapacityBar from '../components/CapacityBar';
import ShareLinkButton from '../components/ShareLinkButton';
import EmptyState from '../components/EmptyState';
import { SkeletonCard } from '../components/Skeleton';

export default function CatalogPage() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [search, setSearch] = useState('');
  const [city, setCity] = useState('');
  const [category, setCategory] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [showFilters, setShowFilters] = useState(false);

  const loadEvents = useCallback(async (params = {}) => {
    setLoading(true);
    setError('');
    try {
      const data = await eventsApi.listPublicEvents(params);
      setEvents(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err.detail || 'No se pudieron cargar los eventos públicos.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEvents({
      search: search.trim(),
      city: city.trim(),
      category,
      date_from: dateFrom,
      date_to: dateTo,
    });
  }, [category, dateFrom, dateTo, loadEvents]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    loadEvents({
      search: search.trim(),
      city: city.trim(),
      category,
      date_from: dateFrom,
      date_to: dateTo,
    });
  };

  const hasActiveFilters = Boolean(search || city || category || dateFrom || dateTo);

  const clearFilters = () => {
    setSearch('');
    setCity('');
    setCategory('');
    setDateFrom('');
    setDateTo('');
    loadEvents({});
  };

  return (
    <div className="space-y-8">
      {/* Editorial Stage Obsidian Hero */}
      <section className="relative overflow-hidden rounded-3xl bg-obsidian-900 text-white px-6 py-8 sm:px-10 sm:py-12 shadow-elevated">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 w-80 h-80 rounded-full bg-coral-600/25 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-28 left-1/3 w-72 h-72 rounded-full bg-amber-500/15 blur-3xl"
        />

        <div className="relative z-10 max-w-3xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/15 text-xs font-semibold text-coral-300 mb-4">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Entradas digitales con QR verificable al instante</span>
          </div>
          <h1 className="text-3xl sm:text-5xl font-display font-bold tracking-tight leading-[1.08]">
            Vive los mejores espectáculos en vivo del Perú
          </h1>
          <p className="text-slate-300 mt-3 text-sm sm:text-base max-w-2xl leading-relaxed">
            Reserva tus localidades en segundos, paga con Yape, Plin, tarjeta o transferencia y
            lleva tus entradas QR listas en tu celular.
          </p>
        </div>

        {/* Unified Search Bar */}
        <form
          onSubmit={handleSearchSubmit}
          className="relative z-10 mt-7 grid grid-cols-1 md:grid-cols-[1fr_200px_auto_auto] gap-2.5 bg-white/10 backdrop-blur-md p-2.5 rounded-2xl border border-white/15"
        >
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar conciertos, teatro, conferencias..."
              className="w-full min-h-[48px] pl-10 pr-4 rounded-xl bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-coral-500"
            />
          </div>

          <div className="relative">
            <MapPin className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="Ciudad (ej. Lima)"
              className="w-full min-h-[48px] pl-10 pr-4 rounded-xl bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-coral-500"
            />
          </div>

          <button
            type="button"
            onClick={() => setShowFilters((v) => !v)}
            className="inline-flex items-center justify-center gap-2 min-h-[48px] px-4 rounded-xl bg-white/10 hover:bg-white/20 text-white text-sm font-semibold border border-white/15 transition-colors"
          >
            <SlidersHorizontal className="w-4 h-4" />
            <span>Fechas</span>
          </button>

          <button type="submit" className="tw-btn-primary">
            <Search className="w-4 h-4" />
            <span>Buscar</span>
          </button>
        </form>

        {/* Expandable Date Filters */}
        {showFilters && (
          <div className="relative z-10 mt-3 grid grid-cols-1 sm:grid-cols-2 gap-3 bg-white/5 border border-white/10 rounded-2xl p-4">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-300 mb-1">
                Desde fecha
              </label>
              <input
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                className="w-full min-h-[44px] px-3.5 rounded-xl bg-white text-slate-900 text-sm"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-300 mb-1">
                Hasta fecha
              </label>
              <input
                type="date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                className="w-full min-h-[44px] px-3.5 rounded-xl bg-white text-slate-900 text-sm"
              />
            </div>
          </div>
        )}
      </section>

      {/* Category Filter Pills (Hick's Law: quick visual scannability) */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          <button
            type="button"
            onClick={() => setCategory('')}
            className={`px-4 py-2 rounded-full text-sm font-semibold transition-all whitespace-nowrap min-h-[40px] ${
              category === ''
                ? 'bg-obsidian-900 text-white shadow-sm'
                : 'bg-white text-slate-600 border border-stone-200 hover:border-stone-400'
            }`}
          >
            Todos los eventos
          </button>
          {EVENT_CATEGORIES.map((cat) => (
            <button
              key={cat.value}
              type="button"
              onClick={() => setCategory(cat.value)}
              className={`px-4 py-2 rounded-full text-sm font-semibold transition-all whitespace-nowrap min-h-[40px] ${
                category === cat.value
                  ? 'bg-coral-600 text-white shadow-sm'
                  : 'bg-white text-slate-600 border border-stone-200 hover:border-stone-400'
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={clearFilters}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-coral-700 hover:text-coral-800 px-3 py-1.5 rounded-lg hover:bg-coral-50 transition-colors"
          >
            <X className="w-3.5 h-3.5" />
            Limpiar filtros
          </button>
        )}
      </div>

      {/* Error State */}
      {error && (
        <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-red-800 text-sm flex items-center justify-between gap-4">
          <span>{error}</span>
          <button type="button" onClick={handleSearchSubmit} className="tw-btn-secondary text-xs">
            Reintentar
          </button>
        </div>
      )}

      {/* Events Grid */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {Array.from({ length: 6 }).map((_, idx) => (
            <SkeletonCard key={idx} />
          ))}
        </div>
      ) : events.length === 0 ? (
        <EmptyState
          icon={Ticket}
          title="No hay eventos disponibles con esos filtros"
          description="Prueba buscando otra ciudad, cambiando de categoría o limpiando los filtros activos."
          action={
            hasActiveFilters ? (
              <button type="button" onClick={clearFilters} className="tw-btn-dark">
                Ver todos los eventos
              </button>
            ) : null
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {events.map((ev) => {
            const catMeta = getCategoryMeta(ev.category);
            const isSoldOut = ev.status === 'agotado' || ev.available_capacity <= 0;
            return (
              <article
                key={ev.id}
                className="tw-card overflow-hidden flex flex-col group hover:shadow-elevated hover:-translate-y-0.5 transition-all duration-200"
              >
                {/* Cover image or stylized TicketWave banner */}
                <Link to={`/eventos/${ev.id}`} className="relative block h-48 overflow-hidden">
                  {ev.cover_image_url ? (
                    <img
                      src={ev.cover_image_url}
                      alt={ev.title}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
                    />
                  ) : (
                    <div
                      className={`w-full h-full bg-gradient-to-br ${catMeta.gradient} p-5 flex flex-col justify-end relative`}
                    >
                      <span className="font-mono text-[11px] uppercase tracking-widest text-white/60">
                        TicketWave Live
                      </span>
                      <p className="font-display font-bold text-xl text-white line-clamp-2 mt-1">
                        {ev.title}
                      </p>
                    </div>
                  )}

                  <div className="absolute top-3 left-3 flex items-center gap-2">
                    <span className="px-2.5 py-1 rounded-full text-[11px] font-bold uppercase tracking-wide bg-obsidian-900/85 text-white backdrop-blur">
                      {catMeta.label}
                    </span>
                  </div>
                  <div className="absolute top-3 right-3">
                    <StatusBadge status={isSoldOut ? 'agotado' : ev.status} />
                  </div>
                </Link>

                {/* Card Body */}
                <div className="p-5 flex-1 flex flex-col justify-between gap-4">
                  <div className="space-y-2.5">
                    <Link
                      to={`/eventos/${ev.id}`}
                      className="block font-display font-bold text-xl text-slate-900 group-hover:text-coral-600 transition-colors leading-snug line-clamp-2"
                    >
                      {ev.title}
                    </Link>

                    <div className="space-y-1.5 text-xs text-slate-600">
                      <div className="flex items-center gap-2">
                        <Calendar className="w-3.5 h-3.5 text-coral-600 shrink-0" />
                        <span className="font-medium">{formatDateTimePE(ev.start_at)}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <MapPin className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                        <span className="truncate">
                          {ev.venue} • {ev.city}
                        </span>
                      </div>
                    </div>

                    <div className="pt-1">
                      <CapacityBar
                        available={ev.available_capacity}
                        total={ev.total_capacity}
                        compact
                      />
                    </div>
                  </div>

                  {/* Card Footer */}
                  <div className="pt-3.5 border-t border-stone-100 flex items-end justify-between gap-2">
                    <div>
                      <p className="text-[11px] uppercase tracking-wider font-semibold text-slate-400">
                        Desde
                      </p>
                      <p className="tabular-price text-xl font-bold text-slate-900">
                        {ev.min_price !== null && ev.min_price !== undefined
                          ? formatCurrency(ev.min_price)
                          : 'Por definir'}
                      </p>
                    </div>

                    <div className="flex items-center gap-2">
                      <ShareLinkButton eventId={ev.id} eventTitle={ev.title} compact />
                      <Link
                        to={`/eventos/${ev.id}`}
                        className={`inline-flex items-center gap-1.5 min-h-[38px] px-3.5 py-1.5 rounded-xl text-xs font-bold transition-colors ${
                          isSoldOut
                            ? 'bg-stone-200 text-slate-700 hover:bg-stone-300'
                            : 'bg-coral-600 text-white hover:bg-coral-700'
                        }`}
                      >
                        <span>{isSoldOut ? 'Ver detalle' : 'Comprar'}</span>
                        <ArrowRight className="w-3.5 h-3.5" />
                      </Link>
                    </div>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
