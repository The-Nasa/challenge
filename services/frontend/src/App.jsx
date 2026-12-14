import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { SettingsProvider } from './context/SettingsContext';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';

import CatalogPage from './pages/CatalogPage';
import EventDetailPage from './pages/EventDetailPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import ForgotPasswordPage from './pages/ForgotPasswordPage';
import ResetPasswordPage from './pages/ResetPasswordPage';
import CheckoutPage from './pages/CheckoutPage';
import MyTicketsPage from './pages/MyTicketsPage';
import ValidatorPage from './pages/ValidatorPage';
import DashboardPage from './pages/DashboardPage';
import ManageEventsPage from './pages/ManageEventsPage';
import EventEditorPage from './pages/EventEditorPage';
import ManagePaymentsPage from './pages/ManagePaymentsPage';
import ManageCouponsPage from './pages/ManageCouponsPage';
import ReportsPage from './pages/ReportsPage';
import AdminUsersPage from './pages/AdminUsersPage';
import AdminAuditPage from './pages/AdminAuditPage';
import AdminSettingsPage from './pages/AdminSettingsPage';

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <SettingsProvider>
          <AuthProvider>
            <Layout>
              <Routes>
                {/* Public Routes */}
                <Route path="/" element={<CatalogPage />} />
                <Route path="/eventos/:id" element={<EventDetailPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/registro" element={<RegisterPage />} />
                <Route path="/recuperar-clave" element={<ForgotPasswordPage />} />
                <Route path="/recuperar-contrasena" element={<ForgotPasswordPage />} />
                <Route path="/restablecer-clave" element={<ResetPasswordPage />} />
                <Route path="/restablecer-contrasena" element={<ResetPasswordPage />} />

                {/* Buyer / Checkout / Tickets */}
                <Route
                  path="/checkout/:orderId"
                  element={
                    <ProtectedRoute allowedRoles={['comprador', 'organizador', 'admin']}>
                      <CheckoutPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/mis-entradas"
                  element={
                    <ProtectedRoute allowedRoles={['comprador', 'organizador', 'admin']}>
                      <MyTicketsPage />
                    </ProtectedRoute>
                  }
                />

                {/* Door QR Check-In Validator */}
                <Route
                  path="/validador"
                  element={
                    <ProtectedRoute allowedRoles={['validador', 'admin']}>
                      <ValidatorPage />
                    </ProtectedRoute>
                  }
                />

                {/* Organizer & Admin Management */}
                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute allowedRoles={['organizador', 'admin']}>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/gestion/eventos"
                  element={
                    <ProtectedRoute allowedRoles={['organizador', 'admin']}>
                      <ManageEventsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/gestion/eventos/:id"
                  element={
                    <ProtectedRoute allowedRoles={['organizador', 'admin']}>
                      <EventEditorPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/gestion/pagos"
                  element={
                    <ProtectedRoute allowedRoles={['organizador', 'admin']}>
                      <ManagePaymentsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/gestion/cupones"
                  element={
                    <ProtectedRoute allowedRoles={['organizador', 'admin']}>
                      <ManageCouponsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/reportes"
                  element={
                    <ProtectedRoute allowedRoles={['organizador', 'admin']}>
                      <ReportsPage />
                    </ProtectedRoute>
                  }
                />

                {/* Admin-only routes */}
                <Route
                  path="/admin/usuarios"
                  element={
                    <ProtectedRoute allowedRoles={['admin']}>
                      <AdminUsersPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin/auditoria"
                  element={
                    <ProtectedRoute allowedRoles={['admin']}>
                      <AdminAuditPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin/configuracion"
                  element={
                    <ProtectedRoute allowedRoles={['admin']}>
                      <AdminSettingsPage />
                    </ProtectedRoute>
                  }
                />

                {/* Fallback */}
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Layout>
          </AuthProvider>
        </SettingsProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
