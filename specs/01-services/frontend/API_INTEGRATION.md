# Integración de API — Frontend SPA hacia Gateway Unificado

El Frontend realiza todas las peticiones con **rutas relativas** (`/api/...`) sobre el mismo origen del Gateway Nginx (Docker) o NGINX Ingress Controller (Amazon EKS), eliminando problemas de CORS y sin hardcodear hostnames ni puertos de microservicios.

---

## 1. Cliente HTTP Centralizado (`src/api/client.js`)

- Base URL: `""` (mismo origen, configurable opcionalmente vía `import.meta.env.VITE_API_BASE_URL || ""`).
- Headers automáticos:
  - `Authorization: Bearer <token>` cuando existe sesión activa en `localStorage`.
  - `Content-Type: application/json` (omitido automáticamente cuando el body es `FormData` para uploads).
- Manejo global de errores:
  - `401 Unauthorized`: dispara evento global `tw:session-expired` (si no es la pantalla `/login`), limpia sesión y redirige a `/login` con mensaje `"Tu sesión expiró por inactividad o fue cerrada"`.
  - `423 Locked`: extrae `detail` del backend y lo muestra destacado en la pantalla de login.
  - Descargas binarias (`PDF`, `.xlsx`, `QR PNG`): función `downloadBlob(url, filename)` enviando `Authorization: Bearer <token>` y generando un `<a download>` temporal seguro.

---

## 2. Mapeo Exacto de Vistas → Endpoints del Gateway

| Vista Frontend | Operaciones HTTP Consumidas |
| :--- | :--- |
| **Catálogo (`/`)** | `GET /api/events/public?search=&city=&category=&date_from=&date_to=`, `GET /api/payments/settings` |
| **Detalle Evento (`/eventos/:id`)** | `GET /api/events/public/{id}`, `POST /api/tickets/orders` (al pulsar "Reservar entradas") |
| **Login / Registro (`/login`, `/registro`)** | `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me` |
| **Logout (Navbar)** | `POST /api/auth/logout` |
| **Recuperación Clave (`/recuperar-clave`, `/restablecer-clave`)** | `POST /api/auth/forgot-password`, `POST /api/auth/reset-password` |
| **Checkout (`/checkout/:orderId`)** | `GET /api/tickets/orders/{id}`, `POST /api/payments/coupons/validate`, `POST /api/payments`, `POST /api/payments/{payment_id}/voucher`, `POST /api/tickets/orders/{id}/cancel` |
| **Mis Entradas (`/mis-entradas`)** | `GET /api/tickets/orders/my`, `GET /api/tickets/my`, `GET /api/tickets/{id}/qr`, `GET /api/tickets/{id}/pdf`, `GET /api/payments/{payment_id}/receipt/pdf` |
| **Validador Puerta (`/validador`)** | `GET /api/events`, `POST /api/tickets/checkin`, `GET /api/tickets/events/{event_id}/attendance` |
| **Dashboard (`/dashboard`)** | `GET /api/payments/dashboard/kpis`, `GET /api/payments/dashboard/charts` |
| **Gestión Eventos (`/gestion/eventos`, `/gestion/eventos/:id`)** | `GET /api/events`, `POST /api/events`, `GET /api/events/{id}`, `PUT /api/events/{id}`, `PATCH /api/events/{id}/status`, `DELETE /api/events/{id}`, `POST /api/events/{id}/cover`, `POST /api/events/{id}/zones`, `PUT /api/events/{id}/zones/{zone_id}`, `DELETE /api/events/{id}/zones/{zone_id}`, `GET /api/tickets/events/{id}/attendance` |
| **Gestión Pagos (`/gestion/pagos`)** | `GET /api/payments`, `GET /api/payments/{id}/receipt/pdf`, `POST /api/payments/{id}/voucher`, `POST /api/payments/{id}/refund` |
| **Cupones (`/gestion/cupones`)** | `GET /api/payments/coupons`, `POST /api/payments/coupons`, `PATCH /api/payments/coupons/{id}` |
| **Reportes (`/reportes`)** | `GET /api/events`, `GET /api/payments/reports/sales`, `GET /api/payments/reports/export/excel`, `GET /api/payments/reports/export/pdf` |
| **Admin Usuarios (`/admin/usuarios`)** | `GET /api/auth/users`, `POST /api/auth/users`, `PATCH /api/auth/users/{id}`, `POST /api/auth/users/{id}/unlock` |
| **Admin Auditoría (`/admin/auditoria`)** | `GET /api/auth/audit-logs` |
| **Admin Configuración (`/admin/configuracion`)** | `GET /api/payments/settings`, `PUT /api/payments/settings`, `POST /api/payments/settings/logo` |
