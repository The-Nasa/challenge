import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Calendar,
  Coffee,
  Copy,
  IceCream,
  MessageCircle,
  Phone,
  Salad,
  Utensils,
  UtensilsCrossed,
} from 'lucide-react';
import { api } from '../api/client';
import { formatDate, getDayNameEs, todayLimaISO } from '../utils/format';
import { useToast } from '../components/Toast';

export default function PublicMenuPage() {
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedDate = searchParams.get('date') || todayLimaISO();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [logoError, setLogoError] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .get('/api/v1/public/menu/today', { date: selectedDate }, { skipAuthRedirect: true })
      .then((res) => {
        if (active) {
          setData(res);
          setLogoError(false);
        }
      })
      .catch(() => {
        if (active) setData(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedDate]);

  const menu = data?.menu;
  const displayDate = data?.menu_date_formatted || formatDate(selectedDate);
  const dayName = getDayNameEs(data?.menu_date || selectedDate);

  const whatsappUrl =
    data?.whatsapp_share_url ||
    (menu
      ? `https://wa.me/?text=${encodeURIComponent(
          `🍽️ *Menú del día (${dayName} ${displayDate}) — ${data?.business_name || 'Mi Pensión'}*\n\n` +
            `🥗 *Entrada:* ${menu.entrada}\n` +
            `🍛 *Plato de fondo:* ${menu.plato_fondo}\n` +
            `🥤 *Bebida:* ${menu.bebida}\n` +
            `🍮 *Postre:* ${menu.postre}\n` +
            (menu.notes ? `\n📝 ${menu.notes}\n` : '') +
            `\nVer menú: ${window.location.href}`
        )}`
      : null);

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      toast.success('Enlace del menú copiado.');
    } catch {
      toast.info('Copia el enlace desde la barra del navegador.');
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-brand-50 via-orange-50/40 to-slate-50 px-4 py-8">
      <div className="mx-auto w-full max-w-lg">
        {/* Header del negocio */}
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-20 w-20 items-center justify-center overflow-hidden rounded-3xl bg-brand-600 text-white shadow-lg shadow-brand-600/20 ring-4 ring-white">
            {data?.logo_url && !logoError ? (
              <img
                src={data.logo_url}
                alt={data.business_name}
                onError={() => setLogoError(true)}
                className="h-full w-full object-cover bg-white"
              />
            ) : (
              <UtensilsCrossed className="h-9 w-9" />
            )}
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            {data?.business_name || 'Menú del Día'}
          </h1>
          {data?.business_phone && (
            <a
              href={`tel:${data.business_phone}`}
              className="mt-1 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-brand-600"
            >
              <Phone className="h-3.5 w-3.5" />
              {data.business_phone}
            </a>
          )}
        </div>

        {/* Tarjeta principal del menú */}
        <div className="overflow-hidden rounded-3xl border border-brand-200/70 bg-white shadow-xl shadow-brand-900/5">
          <div className="flex flex-wrap items-center justify-between gap-2 bg-gradient-to-r from-brand-600 to-amber-500 px-5 py-4 text-white">
            <div className="flex items-center gap-2">
              <Calendar className="h-5 w-5 opacity-90" />
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider opacity-90">
                  Menú del día
                </p>
                <p className="text-base font-extrabold">
                  {dayName}, {displayDate}
                </p>
              </div>
            </div>
            <input
              type="date"
              value={selectedDate}
              onChange={(e) => {
                if (e.target.value) setSearchParams({ date: e.target.value });
              }}
              className="rounded-xl border border-white/30 bg-white/15 px-2.5 py-1.5 text-xs font-semibold text-white backdrop-blur focus:outline-none"
              aria-label="Cambiar fecha del menú"
            />
          </div>

          <div className="p-5 sm:p-6">
            {loading ? (
              <div className="space-y-3 py-8">
                <div className="h-14 animate-pulse rounded-2xl bg-slate-100" />
                <div className="h-14 animate-pulse rounded-2xl bg-slate-100" />
                <div className="h-14 animate-pulse rounded-2xl bg-slate-100" />
                <div className="h-14 animate-pulse rounded-2xl bg-slate-100" />
              </div>
            ) : !menu ? (
              <div className="py-10 text-center">
                <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
                  <UtensilsCrossed className="h-7 w-7" />
                </div>
                <h2 className="text-base font-bold text-slate-800">
                  Menú no publicado para esta fecha
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Aún no se ha registrado el menú del {displayDate}. Vuelve a revisar más tarde.
                </p>
              </div>
            ) : (
              <div className="space-y-3.5">
                <MenuCourseCard
                  icon={Salad}
                  color="emerald"
                  label="Entrada"
                  value={menu.entrada}
                />
                <MenuCourseCard
                  icon={Utensils}
                  color="brand"
                  label="Plato de fondo"
                  value={menu.plato_fondo}
                  featured
                />
                <MenuCourseCard
                  icon={Coffee}
                  color="sky"
                  label="Bebida"
                  value={menu.bebida}
                />
                <MenuCourseCard
                  icon={IceCream}
                  color="amber"
                  label="Postre"
                  value={menu.postre}
                />

                {menu.notes && (
                  <div className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
                    <span className="font-bold text-slate-900">Nota: </span>
                    {menu.notes}
                  </div>
                )}

                <div className="flex flex-col gap-2.5 pt-3 sm:flex-row">
                  {whatsappUrl && (
                    <a
                      href={whatsappUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-whatsapp flex-1 py-3 text-base"
                    >
                      <MessageCircle className="h-5 w-5" />
                      Compartir por WhatsApp
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={copyLink}
                    className="btn-secondary py-3 sm:w-auto"
                  >
                    <Copy className="h-4 w-4" />
                    Copiar enlace
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        <p className="mt-6 text-center text-xs text-slate-400">
          ¡Buen provecho! • Horario Perú (America/Lima)
        </p>
      </div>
    </div>
  );
}

function MenuCourseCard({ icon: Icon, color, label, value, featured = false }) {
  const palette = {
    emerald: 'bg-emerald-50 text-emerald-700 border-emerald-100',
    brand: 'bg-brand-50 text-brand-700 border-brand-200',
    sky: 'bg-sky-50 text-sky-700 border-sky-100',
    amber: 'bg-amber-50 text-amber-700 border-amber-100',
  };
  return (
    <div
      className={`flex items-center gap-3.5 rounded-2xl border p-3.5 ${
        featured ? 'border-brand-200 bg-brand-50/40' : 'border-slate-100 bg-slate-50/70'
      }`}
    >
      <div
        className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${palette[color]}`}
      >
        <Icon className="h-5 w-5" />
      </div>
      <div className="min-w-0">
        <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{label}</p>
        <p className={`font-bold text-slate-900 ${featured ? 'text-base' : 'text-sm'}`}>
          {value || '—'}
        </p>
      </div>
    </div>
  );
}
