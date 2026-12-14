# Dominios, Límites de Microservicios y Matriz de Trazabilidad 100%

Este documento define los **Bounded Contexts** de TicketWave, las reglas estrictas de aislamiento (**Database-per-Service**) validadas por `harness/check_boundaries.py`, y la trazabilidad completa de los **31 Requisitos Funcionales (`RF-01`..`RF-31`)**.

---

## 1. Bounded Contexts y Propiedad Exclusiva de Datos

| Microservicio | Bounded Context | Base de Datos Exclusiva | Tablas Propias | Datos Que NO Puede Tocar |
| :--- | :--- | :--- | :--- | :--- |
| **`auth-service`** | Identidad, sesiones, RBAC, bloqueo de cuentas y auditoría transversal | `auth_db` | `users`, `user_sessions`, `password_reset_tokens`, `audit_logs` | Eventos, zonas, órdenes, tickets, pagos, cupones |
| **`events-service`** | Catálogo público/privado de eventos, recintos, zonas y control atómico de aforo | `events_db` | `events`, `zones` | Credenciales de usuarios, tickets QR, pagos, reembolsos |
| **`tickets-service`** | Órdenes de compra, reservas temporales (15 min), emisión de tickets PDF/QR y check-in en puerta | `tickets_db` | `orders`, `tickets`, `checkin_logs` | Contraseñas, definición mutable de zonas, comprobantes bancarios, cupones |
| **`payments-analytics-service`** | Pagos (Yape/Plin/tarjeta/transferencia), vouchers, boletas PDF, cupones, reembolsos, dashboard, reportes y branding | `payments_db` | `payments`, `refunds`, `coupons`, `platform_settings` | Tablas de `auth_db`, `events_db`, `tickets_db` |
| **`frontend`** | Experiencia de usuario SPA mobile-first en español | Ninguna | Estado de UI / JWT en `localStorage` | Acceso directo a BD o endpoints `/internal/*` |

### Reglas Inquebrantables de Aislamiento
1. **Cero imports cruzados:** Ningún archivo en `services/<svc>/app/` puede importar código de otro servicio hermano.
2. **Cero acceso a BD ajena:** Ningún servicio puede contener referencias a la cadena de conexión ni al nombre de BD de otro servicio (`auth_db`, `events_db`, `tickets_db`, `payments_db`).
3. **Inmutabilidad por snapshots:** `tickets-service` guarda en `orders` y `tickets` un snapshot de `event_title`, `event_start_at`, `venue`, `zone_name` y `unit_price` en el momento de la compra; así los cambios posteriores en `events-service` (RF-12) jamás alteran órdenes ni tickets emitidos.
4. **Sin WhatsApp (decisión explícita en RF-14):** El compartir eventos públicos en `RF-14` se implementa exclusivamente mediante **enlace compartible copiables al portapapeles** (`/eventos/:id` + Web Share API opcional / botón "Copiar enlace"). **NO** se implementa integración ni enlaces a WhatsApp.

---

## 2. Matriz de Trazabilidad 100% (`RF-01` .. `RF-31`)

| RF | Descripción Resumida | Microservicio Dueño | Endpoints Clave | Pantalla / Vista Frontend |
| :---: | :--- | :--- | :--- | :--- |
| **RF-01** | Registro público de compradores e inicio de sesión con correo y contraseña | `auth-service` | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` | `/registro`, `/login` |
| **RF-02** | Cierre de sesión con revocación real y expiración automática por inactividad (30 min) | `auth-service` (+ validación en todos) | `POST /api/auth/logout`, `POST /api/auth/internal/sessions/validate` | Navbar ("Cerrar sesión") + interceptor HTTP 401 |
| **RF-03** | Recuperación de contraseña con token temporal de un solo uso | `auth-service` | `POST /api/auth/forgot-password`, `POST /api/auth/reset-password` | `/recuperar-clave`, `/restablecer-clave` |
| **RF-04** | Roles diferenciados (`admin`, `organizador`, `validador`, `comprador`) | `auth-service` (+ RBAC en todos) | Middleware JWT + `require_roles(...)` en todos los endpoints protegidos | Rutas protegidas por rol + menú dinámico |
| **RF-05** | Admin crea, edita, activa/desactiva usuarios y desbloquea cuentas | `auth-service` | `GET/POST /api/auth/users`, `GET/PATCH /api/auth/users/{user_id}`, `POST /api/auth/users/{user_id}/unlock` | `/admin/usuarios` |
| **RF-06** | Bloqueo temporal (15 min, HTTP `423`) tras 5 intentos fallidos consecutivos | `auth-service` | `POST /api/auth/login` | `/login` (alerta de cuenta bloqueada) |
| **RF-07** | Validación de formato y unicidad de DNI (8 dígitos), celular (9 dígitos) y correo | `auth-service` | `POST /api/auth/register`, `POST/PATCH /api/auth/users` | `/registro`, `/admin/usuarios` |
| **RF-08** | Registro de auditoría transversal (quién hizo qué y cuándo) | `auth-service` (+ llamadas de todos) | `POST /api/auth/internal/audit-logs`, `GET /api/auth/audit-logs` | `/admin/auditoria` |
| **RF-09** | Crear evento con título, descripción, categoría, fechas, recinto, ciudad, portada y organizador | `events-service` | `POST /api/events`, `PUT /api/events/{event_id}`, `POST /api/events/{event_id}/cover` | `/gestion/eventos`, `/gestion/eventos/nuevo` |
| **RF-10** | Configurar múltiples zonas por evento con nombre, precio (`S/`), aforo total y límite por compra | `events-service` | `POST /api/events/{event_id}/zones`, `PUT/DELETE /api/events/{event_id}/zones/{zone_id}` | `/gestion/eventos/:id` (pestaña Zonas) |
| **RF-11** | Estados del evento (`borrador`, `publicado`, `agotado` automático, `finalizado`, `cancelado`) | `events-service` | `PATCH /api/events/{event_id}/status`, `POST /api/events/internal/zones/{zone_id}/reserve` | `/gestion/eventos/:id` (control de estado y badge) |
| **RF-12** | Editar precio de una zona sin afectar órdenes ni tickets ya emitidos | `events-service` + `tickets-service` | `PUT /api/events/{event_id}/zones/{zone_id}` (snapshot inmutable en `tickets_db`) | `/gestion/eventos/:id` (editar zona) |
| **RF-13** | Prohibir eliminar eventos con entradas vendidas/reservadas (`409 Conflict`) | `events-service` | `DELETE /api/events/{event_id}` | `/gestion/eventos` (botón eliminar / cancelar) |
| **RF-14** | Catálogo público sin login, búsqueda/filtros, disponibilidad en vivo y **compartir por enlace (link — sin WhatsApp)** | `events-service` | `GET /api/events/public`, `GET /api/events/public/{event_id}` | `/`, `/eventos/:id` (botón "Copiar enlace") |
| **RF-15** | Crear orden de compra seleccionando evento, zona y cantidad (respetando límite y aforo) | `tickets-service` → `events-service` | `POST /api/tickets/orders` | `/eventos/:id` → `/checkout/:orderId` |
| **RF-16** | Reserva atómica de cupos durante 15 minutos en estado `pendiente_pago` (cero sobreventa) | `tickets-service` → `events-service` | `POST /api/tickets/orders`, `POST /api/events/internal/zones/{zone_id}/reserve` | `/checkout/:orderId` (temporizador regresivo 15:00) |
| **RF-17** | Liberación automática de cupos al expirar (`expirada`) o cancelar (`cancelada`) una orden | `tickets-service` → `events-service` | `POST /api/tickets/orders/{order_id}/cancel`, `POST /api/tickets/orders/expire-stale`, `POST /api/events/internal/zones/{zone_id}/release` | `/checkout/:orderId`, `/mis-entradas` |
| **RF-18** | Emisión automática de tickets individuales con código único alfanumérico + QR al confirmarse el pago | `tickets-service` ← `payments-analytics-service` | `POST /api/tickets/internal/orders/{order_id}/confirm-payment` | `/mis-entradas` |
| **RF-19** | Descarga de entrada en PDF por ticket con datos del evento, zona, asistente, código único y QR escaneable | `tickets-service` | `GET /api/tickets/{ticket_id}/pdf`, `GET /api/tickets/{ticket_id}/qr` | `/mis-entradas` (botón "Descargar PDF" y modal QR) |
| **RF-20** | Portal "Mis Entradas" para comprador con estado de órdenes y descarga directa de tickets PDF/QR | `tickets-service` | `GET /api/tickets/orders/my`, `GET /api/tickets/my` | `/mis-entradas` |
| **RF-21** | Validación / Check-in móvil en puerta con respuesta inmediata verde (`VÁLIDO`) o roja (`RECHAZADO`) | `tickets-service` | `POST /api/tickets/checkin` | `/validador` (pantalla móvil de puerta) |
| **RF-22** | Panel de asistencia en vivo por evento: vendidas vs. ingresadas, % ocupación por zona y log de check-in | `tickets-service` | `GET /api/tickets/events/{event_id}/attendance` | `/validador` (pestaña Asistencia) y `/gestion/eventos/:id` |
| **RF-23** | Registrar/confirmar pago (`yape`, `plin`, `tarjeta`, `transferencia`), nro. operación y monto exacto | `payments-analytics-service` → `tickets-service` | `POST /api/payments`, `GET /api/payments` | `/checkout/:orderId`, `/gestion/pagos` |
| **RF-24** | Adjuntar comprobante de pago (PNG/JPEG/WEBP) para Yape/Plin/transferencia | `payments-analytics-service` | `POST /api/payments/{payment_id}/voucher`, `GET /api/payments/media/{filename}` | `/checkout/:orderId`, `/gestion/pagos` |
| **RF-25** | Generar comprobante/boleta de compra en PDF por cada orden pagada | `payments-analytics-service` | `GET /api/payments/{payment_id}/receipt/pdf` | `/mis-entradas`, `/gestion/pagos` |
| **RF-26** | Reembolsar/anular pago con motivo obligatorio, auditoría, invalidación de QR y devolución de aforo | `payments-analytics-service` → `tickets-service` → `events-service` | `POST /api/payments/{payment_id}/refund` | `/gestion/pagos` (modal de reembolso) |
| **RF-27** | Cupones/códigos promocionales (porcentaje o monto fijo, vigencia y límite de usos) | `payments-analytics-service` | `GET/POST/PATCH /api/payments/coupons`, `POST /api/payments/coupons/validate`, `POST /api/payments/internal/coupons/preview` | `/checkout/:orderId`, `/gestion/cupones` |
| **RF-28** | Dashboard ejecutivo con KPIs (ingresos netos totales y del mes, entradas vendidas, ocupación, eventos activos, reembolsos) | `payments-analytics-service` → `events-service` | `GET /api/payments/dashboard/kpis` | `/dashboard` |
| **RF-29** | Gráficos de ingresos y entradas de los últimos 6 meses y comparativa por evento y método de pago | `payments-analytics-service` | `GET /api/payments/dashboard/charts` | `/dashboard` |
| **RF-30** | Reportes filtrables (ventas, asistentes/check-in, reembolsos) con exportación a Excel (`.xlsx`) y PDF | `payments-analytics-service` → `tickets-service` | `GET /api/payments/reports/sales`, `GET /api/payments/reports/export/excel`, `GET /api/payments/reports/export/pdf` | `/reportes` |
| **RF-31** | Datos de plataforma/productora configurables (nombre comercial, RUC opcional, logo, teléfono, dirección) usados en PDFs | `payments-analytics-service` (leído por `tickets-service`) | `GET/PUT /api/payments/settings`, `POST /api/payments/settings/logo`, `GET /api/payments/internal/settings` | `/admin/configuracion` |
