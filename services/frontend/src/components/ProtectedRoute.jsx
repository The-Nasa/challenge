import { Navigate, useLocation, Link } from 'react-router-dom';
import { ShieldAlert, ArrowLeft } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ allowedRoles, children }) {
  const { user, isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-[50vh] flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 rounded-full border-4 border-stone-200 border-t-coral-600 animate-spin" />
          <p className="text-sm font-medium text-slate-500">Verificando sesión...</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />;
  }

  if (allowedRoles && allowedRoles.length > 0 && !allowedRoles.includes(user.role)) {
    return (
      <div className="max-w-lg mx-auto my-12 tw-card p-8 text-center">
        <div className="w-14 h-14 rounded-2xl bg-red-50 border border-red-200 flex items-center justify-center mx-auto mb-4">
          <ShieldAlert className="w-7 h-7 text-red-600" />
        </div>
        <h2 className="text-xl font-display font-bold text-slate-900">Acceso restringido</h2>
        <p className="text-sm text-slate-600 mt-2">
          Tu rol actual (<span className="font-semibold">{user.role}</span>) no tiene permisos para
          acceder a esta sección.
        </p>
        <div className="mt-6 flex justify-center">
          <Link to="/" className="tw-btn-dark">
            <ArrowLeft className="w-4 h-4" />
            Volver al catálogo
          </Link>
        </div>
      </div>
    );
  }

  return children;
}
