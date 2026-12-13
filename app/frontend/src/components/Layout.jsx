import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Bell,
  CalendarClock,
  CreditCard,
  ExternalLink,
  LayoutDashboard,
  LogOut,
  Menu as MenuIcon,
  MessageCircle,
  Settings,
  ShieldCheck,
  Truck,
  Users,
  UtensilsCrossed,
  X,
  ClipboardList,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../api/client';
import { formatCurrency, formatDate } from '../utils/format';

const ADMIN_NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/entregas', label: 'Entregas', icon: Truck },
  { to: '/clientes', label: 'Clientes', icon: Users },
  { to: '/planes', label: 'Planes', icon: ClipboardList },
  { to: '/suscripciones', label: 'Suscripciones', icon: CalendarClock },
  { to: '/pagos', label: 'Pagos y Morosos', icon: CreditCard },
  { to: '/menu', label: 'Menú del día', icon: UtensilsCrossed },
  { to: '/reportes', label: 'Reportes', icon: BarChart3 },
  { to: '/usuarios', label: 'Usuarios', icon: ShieldCheck },
  { to: '/configuracion', label: 'Configuración', icon: Settings },
];

const OPERADOR_NAV = [
  { to: '/entregas', label: 'Entregas', icon: Truck },
  { to: '/clientes', label: 'Clientes', icon: Users },
  { to: '/menu', label: 'Menú del día', icon: UtensilsCrossed },
];

export default function Layout() {
  const { user, isAdmin, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState(null);
  const [business, setBusiness] = useState({ business_name: 'Mi Pensión', logo_url: null });
  const [logoError, setLogoError] = useState(false);
  const [logoVersion, setLogoVersion] = useState(Date.now());
  const notifRef = useRef(null);

  const navItems = isAdmin ? ADMIN_NAV : OPERADOR_NAV;

  useEffect(() => {
    setDrawerOpen(false);
    setNotifOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    const loadBusiness = async () => {
      try {
        const data = await api.get('/api/v1/business');
        if (active && data) {
          setBusiness(data);
          setLogoError(false);
          setLogoVersion(Date.now());
        }
      } catch {
        // fallback defaults
      }
    };
    loadBusiness();
    const onBizUpdate = () => loadBusiness();
    window.addEventListener('business:updated', onBizUpdate);
    return () => {
      active = false;
      window.removeEventListener('business:updated', onBizUpdate);
    };
  }, []);

  useEffect(() => {
    if (!isAdmin) return;
    let active = true;
    const loadNotifs = async () => {
      try {
        const data = await api.get('/api/v1/notifications');
        if (active) setNotifications(data);
      } catch {
        // ignore
      }
    };
    loadNotifs();
    const interval = setInterval(loadNotifs, 120000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [isAdmin, location.pathname]);

  useEffect(() => {
    const onOutside = (e) => {
      if (notifRef.current && !notifRef.current.contains(e.target)) {
        setNotifOpen(false);
      }
    };
    document.addEventListener('mousedown', onOutside);
    return () => document.removeEventListener('mousedown', onOutside);
  }, []);

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  const totalAlerts = notifications?.total_alerts || 0;

  const mobileBottomItems = isAdmin
    ? [
        { to: '/', label: 'Inicio', icon: LayoutDashboard, end: true },
        { to: '/entregas', label: 'Entregas', icon: Truck },
        { to: '/clientes', label: 'Clientes', icon: Users },
        { to: '/pagos', label: 'Pagos', icon: CreditCard },
      ]
    : [
        { to: '/entregas', label: 'Entregas', icon: Truck },
        { to: '/clientes', label: 'Clientes', icon: Users },
        { to: '/menu', label: 'Menú', icon: UtensilsCrossed },
      ];

  const renderBrand = () => (
    <div className="flex items-center gap-3">
      {business.logo_url && !logoError ? (
        <img
          src={`${business.logo_url}?v=${logoVersion}`}
          alt={business.business_name}
          onError={() => setLogoError(true)}
          className="h-9 w-9 rounded-xl border border-slate-200 object-cover bg-white"
        />
      ) : (
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm">
          <UtensilsCrossed className="h-5 w-5" />
        </div>
      )}
      <div className="min-w-0">
        <p className="truncate text-sm font-bold text-slate-900">
          {business.business_name || 'Mi Pensión'}
        </p>
        <p className="text-[11px] font-medium text-slate-500">
          {isAdmin ? 'Panel Administrador' : 'Modo Operador'}
        </p>
      </div>
    </div>
  );

  const renderNavLinks = (onClick) => (
    <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
      {navItems.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onClick}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive
                  ? 'bg-brand-50 text-brand-700 shadow-sm ring-1 ring-brand-200/70'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`
            }
          >
            <Icon className="h-5 w-5 shrink-0" />
            <span className="truncate">{item.label}</span>
          </NavLink>
        );
      })}

      <div className="my-3 border-t border-slate-100 pt-3">
        <a
          href="/menu-hoy"
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-sm font-medium text-emerald-700 transition hover:bg-emerald-50"
        >
          <span className="flex items-center gap-3">
            <UtensilsCrossed className="h-4 w-4" />
            Menú público (/menu-hoy)
          </span>
          <ExternalLink className="h-3.5 w-3.5 opacity-70" />
        </a>
      </div>
    </nav>
  );

  return (
    <div className="min-h-screen bg-slate-50 lg:flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-64 lg:flex-col lg:border-r lg:border-slate-200 lg:bg-white">
        <div className="flex h-16 items-center border-b border-slate-100 px-4">{renderBrand()}</div>
        {renderNavLinks()}
        <div className="border-t border-slate-100 p-3">
          <div className="mb-2 rounded-xl bg-slate-50 px-3 py-2">
            <p className="truncate text-xs font-bold text-slate-800">{user?.full_name}</p>
            <p className="truncate text-[11px] text-slate-500">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700"
          >
            <LogOut className="h-4 w-4" />
            Cerrar sesión
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/50 backdrop-blur-[1px]"
            onClick={() => setDrawerOpen(false)}
          />
          <div className="fixed inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-white shadow-2xl">
            <div className="flex h-16 items-center justify-between border-b border-slate-100 px-4">
              {renderBrand()}
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="rounded-xl p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                aria-label="Cerrar menú"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderNavLinks(() => setDrawerOpen(false))}
            <div className="border-t border-slate-100 p-3">
              <div className="mb-2 rounded-xl bg-slate-50 px-3 py-2">
                <p className="truncate text-xs font-bold text-slate-800">{user?.full_name}</p>
                <p className="truncate text-[11px] text-slate-500">{user?.email}</p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="flex w-full items-center justify-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs font-semibold text-rose-700"
              >
                <LogOut className="h-4 w-4" />
                Cerrar sesión
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-h-screen flex-1 flex-col lg:pl-64">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:h-16 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="rounded-xl p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Abrir menú"
            >
              <MenuIcon className="h-5 w-5" />
            </button>
            <div className="lg:hidden">{renderBrand()}</div>
            <div className="hidden lg:block">
              <p className="text-xs font-medium text-slate-500">
                Hora Perú (America/Lima) • Moneda PEN (S/)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {isAdmin && (
              <div className="relative" ref={notifRef}>
                <button
                  type="button"
                  onClick={() => setNotifOpen((v) => !v)}
                  className="relative rounded-xl border border-slate-200 bg-white p-2 text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
                  aria-label="Alertas y notificaciones"
                >
                  <Bell className="h-5 w-5" />
                  {totalAlerts > 0 && (
                    <span className="absolute -right-1 -top-1 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white shadow">
                      {totalAlerts > 99 ? '99+' : totalAlerts}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 max-w-[92vw] overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl sm:w-96">
                    <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-4 py-3">
                      <span className="text-sm font-bold text-slate-900">
                        Alertas ({totalAlerts})
                      </span>
                      <Link
                        to="/"
                        onClick={() => setNotifOpen(false)}
                        className="text-xs font-semibold text-brand-600 hover:underline"
                      >
                        Ver en Dashboard
                      </Link>
                    </div>
                    <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
                      {totalAlerts === 0 ? (
                        <p className="px-4 py-8 text-center text-sm text-slate-500">
                          Sin alertas pendientes por vencer o vencidas.
                        </p>
                      ) : (
                        <>
                          {(notifications?.expired || []).map((item) => (
                            <div key={`exp-${item.subscription_id}`} className="p-3.5">
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <Link
                                    to={`/clientes/${item.client_id}`}
                                    className="text-sm font-bold text-slate-900 hover:text-brand-600"
                                  >
                                    {item.client_name}
                                  </Link>
                                  <p className="text-xs text-rose-600 font-medium">
                                    Vencida hace {item.days_overdue} día(s) • Deuda:{' '}
                                    {formatCurrency(item.pending_balance)}
                                  </p>
                                  <p className="text-[11px] text-slate-500">
                                    {item.plan_name} (venció {formatDate(item.end_date)})
                                  </p>
                                </div>
                                {item.whatsapp_collection_url && (
                                  <a
                                    href={item.whatsapp_collection_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                                  >
                                    <MessageCircle className="h-3.5 w-3.5" />
                                    Cobrar
                                  </a>
                                )}
                              </div>
                            </div>
                          ))}
                          {(notifications?.expiring_soon || []).map((item) => (
                            <div key={`soon-${item.subscription_id}`} className="p-3.5">
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <Link
                                    to={`/clientes/${item.client_id}`}
                                    className="text-sm font-bold text-slate-900 hover:text-brand-600"
                                  >
                                    {item.client_name}
                                  </Link>
                                  <p className="text-xs text-amber-700 font-medium">
                                    Vence en {item.days_remaining} día(s) ({formatDate(item.end_date)})
                                  </p>
                                  <p className="text-[11px] text-slate-500">{item.plan_name}</p>
                                </div>
                                {item.whatsapp_renewal_url && (
                                  <a
                                    href={item.whatsapp_renewal_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-200 hover:bg-emerald-100"
                                  >
                                    <MessageCircle className="h-3.5 w-3.5" />
                                    Renovar
                                  </a>
                                )}
                              </div>
                            </div>
                          ))}
                        </>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            <button
              type="button"
              onClick={handleLogout}
              className="hidden items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 hover:text-rose-600 sm:inline-flex lg:hidden"
            >
              <LogOut className="h-4 w-4" />
              Salir
            </button>
          </div>
        </header>

        {/* Page Container */}
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 pb-24 pt-5 sm:px-6 lg:pb-10 lg:pt-6">
          <Outlet />
        </main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav className="pb-safe fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white/95 backdrop-blur lg:hidden">
        <div className="flex items-center justify-around px-1 pt-1.5">
          {mobileBottomItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex min-w-[60px] flex-col items-center gap-0.5 rounded-xl px-2 py-1.5 text-[11px] font-semibold transition ${
                    isActive ? 'text-brand-600' : 'text-slate-500'
                  }`
                }
              >
                <Icon className="h-5 w-5" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="flex min-w-[60px] flex-col items-center gap-0.5 rounded-xl px-2 py-1.5 text-[11px] font-semibold text-slate-500"
          >
            <MenuIcon className="h-5 w-5" />
            <span>Más</span>
          </button>
        </div>
      </nav>
    </div>
  );
}
