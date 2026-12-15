import { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Ticket,
  CalendarDays,
  QrCode,
  BarChart3,
  CreditCard,
  Tag,
  FileSpreadsheet,
  Users,
  ShieldCheck,
  Settings,
  LogOut,
  LogIn,
  Menu,
  X,
  Compass,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useSettings } from '../context/SettingsContext';
import { useToast } from '../context/ToastContext';
import StatusBadge from './StatusBadge';

function getNavigationForRole(role) {
  const publicItems = [
    { to: '/', label: 'Eventos', icon: Compass, exact: true },
  ];

  if (!role) return { primary: publicItems, management: [], admin: [] };

  const primary = [...publicItems];
  if (['comprador', 'organizador', 'admin'].includes(role)) {
    primary.push({ to: '/mis-entradas', label: 'Mis Entradas', icon: Ticket });
  }
  if (['validador', 'admin'].includes(role)) {
    primary.push({ to: '/validador', label: 'Validador Puerta', icon: QrCode });
  }

  const management = [];
  if (['organizador', 'admin'].includes(role)) {
    management.push(
      { to: '/dashboard', label: 'Dashboard', icon: BarChart3 },
      { to: '/gestion/eventos', label: 'Eventos', icon: CalendarDays },
      { to: '/gestion/pagos', label: 'Pagos', icon: CreditCard },
      { to: '/gestion/cupones', label: 'Cupones', icon: Tag },
      { to: '/reportes', label: 'Reportes', icon: FileSpreadsheet }
    );
  }

  const admin = [];
  if (role === 'admin') {
    admin.push(
      { to: '/admin/usuarios', label: 'Usuarios', icon: Users },
      { to: '/admin/auditoria', label: 'Auditoría', icon: ShieldCheck },
      { to: '/admin/configuracion', label: 'Configuración', icon: Settings }
    );
  }

  return { primary, management, admin };
}

export default function Layout({ children }) {
  const { user, isAuthenticated, logout } = useAuth();
  const { settings } = useSettings();
  const toast = useToast();
  const navigate = useNavigate();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const nav = getNavigationForRole(user?.role);
  const allNavItems = [...nav.primary, ...nav.management, ...nav.admin];

  const handleLogout = async () => {
    await logout();
    setDrawerOpen(false);
    toast.info('Sesión cerrada correctamente');
    navigate('/login');
  };

  // Bottom mobile quick tabs (max 4 items — Hick's Law & Fitts's Law)
  const mobileBottomTabs = (() => {
    if (!isAuthenticated) {
      return [
        { to: '/', label: 'Eventos', icon: Compass, exact: true },
        { to: '/login', label: 'Ingresar', icon: LogIn },
      ];
    }
    if (user.role === 'validador') {
      return [
        { to: '/validador', label: 'Escáner', icon: QrCode },
        { to: '/', label: 'Eventos', icon: Compass, exact: true },
      ];
    }
    if (user.role === 'comprador') {
      return [
        { to: '/', label: 'Eventos', icon: Compass, exact: true },
        { to: '/mis-entradas', label: 'Mis Entradas', icon: Ticket },
      ];
    }
    return [
      { to: '/', label: 'Catálogo', icon: Compass, exact: true },
      { to: '/dashboard', label: 'Dashboard', icon: BarChart3 },
      { to: '/gestion/eventos', label: 'Eventos', icon: CalendarDays },
      user.role === 'admin'
        ? { to: '/validador', label: 'Puerta', icon: QrCode }
        : { to: '/mis-entradas', label: 'Entradas', icon: Ticket },
    ];
  })();

  const navLinkClass = ({ isActive }) =>
    `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors ${
      isActive
        ? 'bg-coral-600 text-white shadow-sm'
        : 'text-slate-300 hover:text-white hover:bg-white/10'
    }`;

  return (
    <div className="min-h-screen flex bg-canvas text-slate-900">
      {/* Desktop / Laptop Left Sidebar (only when authenticated) */}
      {isAuthenticated && (
        <aside
          aria-label="Menú lateral principal"
          className="hidden lg:flex lg:flex-col lg:w-64 lg:shrink-0 bg-obsidian-900 text-white border-r border-white/10 sticky top-0 h-screen"
        >
        {/* Sidebar Brand */}
        <div className="h-16 px-5 flex items-center border-b border-white/10 shrink-0">
          <Link to="/" className="flex items-center gap-2.5 min-w-0 group focus:outline-none">
            {settings.logo_url ? (
              <img
                src={settings.logo_url}
                alt={settings.business_name}
                className="w-9 h-9 rounded-xl object-cover bg-white p-0.5 shrink-0"
              />
            ) : (
              <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-coral-500 to-coral-700 flex items-center justify-center shadow-sm shrink-0 group-hover:scale-105 transition-transform">
                <Sparkles className="w-5 h-5 text-white" />
              </div>
            )}
            <div className="min-w-0">
              <span className="font-display font-bold text-base tracking-tight block truncate">
                {settings.business_name || 'TicketWave'}
              </span>
              <span className="text-[10px] font-mono uppercase tracking-widest text-coral-400 block leading-none">
                Eventos • QR Live
              </span>
            </div>
          </Link>
        </div>

        {/* Sidebar Navigation Groups */}
        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
          <div className="space-y-1">
            <p className="px-3.5 text-[10px] font-mono uppercase tracking-widest text-slate-400">
              Principal
            </p>
            {nav.primary.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.exact} className={navLinkClass}>
                <item.icon className="w-4 h-4 shrink-0" />
                {item.label}
              </NavLink>
            ))}
          </div>

          {nav.management.length > 0 && (
            <div className="space-y-1">
              <p className="px-3.5 text-[10px] font-mono uppercase tracking-widest text-slate-400">
                Gestión
              </p>
              {nav.management.map((item) => (
                <NavLink key={item.to} to={item.to} className={navLinkClass}>
                  <item.icon className="w-4 h-4 shrink-0" />
                  {item.label}
                </NavLink>
              ))}
            </div>
          )}

          {nav.admin.length > 0 && (
            <div className="space-y-1">
              <p className="px-3.5 text-[10px] font-mono uppercase tracking-widest text-slate-400">
                Administración
              </p>
              {nav.admin.map((item) => (
                <NavLink key={item.to} to={item.to} className={navLinkClass}>
                  <item.icon className="w-4 h-4 shrink-0" />
                  {item.label}
                </NavLink>
              ))}
            </div>
          )}
        </nav>

        {/* Sidebar Footer: User / Logout */}
        <div className="p-3 border-t border-white/10 shrink-0">
          <div className="flex items-center justify-between gap-2 px-2 py-1.5 rounded-xl bg-white/5">
            <div className="min-w-0">
              <p className="text-xs font-semibold text-white truncate">{user.full_name}</p>
              <p className="text-[10px] text-coral-400 uppercase font-mono">{user.role}</p>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Cerrar sesión"
              className="p-2 rounded-lg text-slate-300 hover:text-white hover:bg-red-600 transition-colors shrink-0"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>
      )}

      {/* Main Column (Top Header + Content + Footer) */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Header */}
        <header
          className={`sticky top-0 z-40 border-b shadow-sm ${
            isAuthenticated
              ? 'bg-obsidian-900 lg:bg-white/95 lg:backdrop-blur text-white lg:text-slate-900 border-white/10 lg:border-stone-200'
              : 'bg-obsidian-900 text-white border-white/10'
          }`}
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
            {/* Brand (always visible when logged out; mobile/tablet only when logged in) */}
            <Link
              to="/"
              className={`flex items-center gap-2.5 min-w-0 group focus:outline-none ${
                isAuthenticated ? 'lg:hidden' : ''
              }`}
            >
              {settings.logo_url ? (
                <img
                  src={settings.logo_url}
                  alt={settings.business_name}
                  className="w-9 h-9 rounded-xl object-cover bg-white p-0.5 shrink-0"
                />
              ) : (
                <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-coral-500 to-coral-700 flex items-center justify-center shadow-sm shrink-0">
                  <Sparkles className="w-5 h-5 text-white" />
                </div>
              )}
              <div className="min-w-0">
                <span className="font-display font-bold text-lg tracking-tight block truncate">
                  {settings.business_name || 'TicketWave'}
                </span>
                {!isAuthenticated && (
                  <span className="text-[10px] font-mono uppercase tracking-widest text-coral-400 hidden sm:block leading-none">
                    Eventos • QR Live
                  </span>
                )}
              </div>
            </Link>

            {isAuthenticated ? (
              <div className="hidden lg:flex items-center gap-2 text-xs font-mono text-slate-500">
                <span className="inline-block w-2 h-2 rounded-full bg-emerald-500" />
                <span>America/Lima • PEN (S/)</span>
              </div>
            ) : (
              <nav className="hidden lg:flex items-center gap-1">
                <NavLink
                  to="/"
                  end
                  className={({ isActive }) =>
                    `flex items-center gap-2 px-3.5 py-2 rounded-xl text-sm font-medium transition-colors ${
                      isActive ? 'bg-coral-600 text-white shadow-sm' : 'text-slate-300 hover:text-white hover:bg-white/10'
                    }`
                  }
                >
                  <Compass className="w-4 h-4 shrink-0" />
                  Eventos
                </NavLink>
              </nav>
            )}

            {/* Right Auth / Drawer Trigger */}
            <div className="flex items-center gap-2 shrink-0">
              {isAuthenticated ? (
                <div className="hidden sm:flex items-center gap-2.5">
                  <div className="text-right leading-tight">
                    <p className="text-xs font-semibold text-white lg:text-slate-900 max-w-[160px] truncate">
                      {user.full_name}
                    </p>
                    <p className="text-[10px] text-slate-400 lg:text-slate-500 uppercase font-mono">{user.role}</p>
                  </div>
                  <button
                    type="button"
                    onClick={handleLogout}
                    title="Cerrar sesión"
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-white/10 lg:bg-stone-100 hover:bg-red-600 text-white lg:text-slate-700 lg:hover:text-white transition-colors min-h-[40px]"
                  >
                    <LogOut className="w-4 h-4" />
                    <span className="hidden xl:inline">Salir</span>
                  </button>
                </div>
              ) : (
                <div className="hidden sm:flex items-center gap-2">
                  <Link
                    to="/login"
                    className="px-3.5 py-2 rounded-xl text-sm font-semibold text-slate-200 lg:text-slate-700 hover:text-white lg:hover:text-slate-900 hover:bg-white/10 lg:hover:bg-stone-100 transition-colors"
                  >
                    Iniciar sesión
                  </Link>
                  <Link
                    to="/registro"
                    className="px-4 py-2 rounded-xl text-sm font-semibold bg-coral-600 hover:bg-coral-500 text-white transition-colors shadow-sm"
                  >
                    Crear cuenta
                  </Link>
                </div>
              )}

              <button
                type="button"
                onClick={() => setDrawerOpen((v) => !v)}
                aria-label="Abrir menú de navegación"
                className="lg:hidden p-2.5 rounded-xl bg-white/10 hover:bg-white/20 text-white transition-colors min-h-[44px] min-w-[44px] flex items-center justify-center"
              >
                {drawerOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
              </button>
            </div>
          </div>
        </header>

      {/* Mobile / Tablet Slide-over Navigation Drawer */}
      {drawerOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden bg-obsidian-900/70 backdrop-blur-[2px]"
          onClick={() => setDrawerOpen(false)}
        >
          <aside
            className="w-80 max-w-[86vw] h-full bg-obsidian-900 text-white p-5 flex flex-col justify-between overflow-y-auto shadow-elevated"
            onClick={(e) => e.stopPropagation()}
          >
            <div>
              <div className="flex items-center justify-between pb-4 border-b border-white/10">
                <span className="font-display font-bold text-lg">
                  {settings.business_name || 'TicketWave'}
                </span>
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  className="p-2 rounded-xl hover:bg-white/10"
                  aria-label="Cerrar menú"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {isAuthenticated && (
                <div className="mt-4 p-3.5 rounded-xl bg-white/5 border border-white/10">
                  <p className="font-semibold text-sm truncate">{user.full_name}</p>
                  <p className="text-xs text-slate-400 truncate">{user.email}</p>
                  <div className="mt-2">
                    <StatusBadge status={user.role} />
                  </div>
                </div>
              )}

              <div className="mt-5 space-y-1">
                {allNavItems.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.exact}
                    onClick={() => setDrawerOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3.5 py-3 rounded-xl text-sm font-semibold min-h-[46px] transition-colors ${
                        isActive
                          ? 'bg-coral-600 text-white'
                          : 'text-slate-300 hover:bg-white/10 hover:text-white'
                      }`
                    }
                  >
                    <item.icon className="w-5 h-5 shrink-0" />
                    {item.label}
                  </NavLink>
                ))}
              </div>
            </div>

            <div className="pt-4 border-t border-white/10 mt-6 space-y-2">
              {isAuthenticated ? (
                <button
                  type="button"
                  onClick={handleLogout}
                  className="w-full flex items-center justify-center gap-2 min-h-[48px] px-4 py-2.5 rounded-xl bg-red-600/90 hover:bg-red-600 text-white font-semibold text-sm"
                >
                  <LogOut className="w-4 h-4" />
                  Cerrar sesión
                </button>
              ) : (
                <>
                  <Link
                    to="/login"
                    onClick={() => setDrawerOpen(false)}
                    className="w-full flex items-center justify-center gap-2 min-h-[48px] px-4 rounded-xl bg-white/10 hover:bg-white/20 text-white font-semibold text-sm"
                  >
                    Iniciar sesión
                  </Link>
                  <Link
                    to="/registro"
                    onClick={() => setDrawerOpen(false)}
                    className="w-full flex items-center justify-center gap-2 min-h-[48px] px-4 rounded-xl bg-coral-600 hover:bg-coral-500 text-white font-semibold text-sm"
                  >
                    Crear cuenta
                  </Link>
                </>
              )}
            </div>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 pb-24 lg:pb-10">
        {children}
      </main>

      {/* Editorial Footer */}
      <footer className="hidden lg:block border-t border-stone-200 bg-white">
        <div className="max-w-7xl mx-auto px-6 lg:px-8 py-5 flex flex-wrap items-center justify-between gap-4 text-xs text-slate-500">
          <div className="flex items-center gap-2">
            <span className="font-display font-bold text-slate-800">
              {settings.business_name || 'TicketWave'}
            </span>
            {settings.ruc && <span className="font-mono">• RUC {settings.ruc}</span>}
            {settings.address && <span>• {settings.address}</span>}
          </div>
          <div className="flex items-center gap-4">
            {settings.support_email && <span>{settings.support_email}</span>}
            {settings.phone && <span className="font-mono">Tel. {settings.phone}</span>}
            <span className="font-mono text-slate-400">America/Lima (PEN S/)</span>
          </div>
        </div>
      </footer>

      {/* Mobile Bottom Navigation Bar (Fitts's Law: ≥48px targets) */}
      <nav
        aria-label="Navegación rápida móvil"
        className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-white/95 backdrop-blur border-t border-stone-200 px-2 py-1.5 shadow-[0_-4px_16px_rgba(15,23,42,0.06)]"
      >
        <div
          className="grid gap-1 max-w-md mx-auto"
          style={{ gridTemplateColumns: `repeat(${mobileBottomTabs.length}, minmax(0, 1fr))` }}
        >
          {mobileBottomTabs.map((tab) => (
            <NavLink
              key={tab.to}
              to={tab.to}
              end={tab.exact}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 min-h-[48px] rounded-xl text-[11px] font-semibold transition-colors ${
                  isActive ? 'text-coral-600 bg-coral-50' : 'text-slate-500 hover:text-slate-800'
                }`
              }
            >
              <tab.icon className="w-5 h-5" />
              <span>{tab.label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
      </div>
    </div>
  );
}
