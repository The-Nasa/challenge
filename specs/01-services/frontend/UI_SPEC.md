# Especificación de Interfaz de Usuario — Frontend SPA (`services/frontend/`)

**Stack Obligatorio:** React 18 + Vite + Tailwind CSS + React Router v6 + Recharts (o gráficos SVG responsivos) + Nginx (producción)  
**Diseño:** Mobile-First (`375px` → `768px` → `1280px`), 100% en español, soles (`S/`), fechas `dd/mm/yyyy` (`America/Lima`).

---

## 1. Identidad Visual y Principios UX

- **Marca:** Nombre comercial y logo cargados dinámicamente desde `GET /api/payments/settings` (fallback: **TicketWave**).
- **Paleta:** Indigo/Violet profesional (`#4F46E5`) para acciones primarias, Slate limpio para fondos, Emerald (`#10B981`) para `VÁLIDO` / disponible, Rose (`#EF4444`) para `RECHAZADO` / agotado / reembolso, Amber (`#F59E0B`) para `pendiente_pago`.
- **Mobile-First Prioritario (`RNF-02`):**
  - Menú superior responsive con drawer móvil limpio.
  - Botones táctiles de al menos `44px` de altura en catálogo, checkout, "Mis Entradas" (QR en pantalla grande con alto contraste) y validador en puerta.
  - En `/validador`, retroalimentación visual inmediata a pantalla destacada: tarjeta gigante **VERDE (`VÁLIDO — Ingreso registrado`)** o **ROJA (`RECHAZADO — <Motivo>`)** con botón rápido "Escanear siguiente".
- **Compartir Eventos (`RF-14`, SIN WhatsApp):**
  - Cada tarjeta y página de detalle de evento incluye un botón **"Copiar enlace"** que copia `${window.location.origin}/eventos/${event.id}` al portapapeles (con fallback `execCommand` + toast `"¡Enlace copiado!"` y Web Share API nativa opcional si el navegador móvil la soporta). **Prohibido incluir botones o enlaces de WhatsApp.**

---

## 2. Mapa de Rutas y Control de Acceso en UI

| Ruta Frontend | Pantalla | Roles Permitidos | RFs Asociados |
| :--- | :--- | :--- | :--- |
| `/` | Catálogo Público de Eventos (búsqueda por nombre/ciudad, filtro categoría y fechas, botón "Copiar enlace") | Público (sin login) + todos | `RF-14` |
| `/eventos/:id` | Detalle Público del Evento (portada, recinto, mapa de zonas con aforo en tiempo real, botón "Copiar enlace", selector de zona/cantidad para comprar) | Público + todos | `RF-14`, `RF-15` |
| `/login` | Inicio de sesión (manejo explícito de cuenta bloqueada 15 min HTTP `423`) | Público | `RF-01`, `RF-06` |
| `/registro` | Registro público de comprador (nombre, DNI 8 dígitos, celular 9 dígitos, correo, contraseña) | Público | `RF-01`, `RF-07` |
| `/recuperar-clave` | Solicitud de recuperación de contraseña (muestra token demo en entorno sin SMTP para flujo completo) | Público | `RF-03` |
| `/restablecer-clave` | Cambio de contraseña con token temporal de un solo uso | Público | `RF-03` |
| `/checkout/:orderId` | Checkout de orden: temporizador regresivo 15:00 (`expires_at`), cupón promocional, método de pago (`yape`, `plin`, `tarjeta`, `transferencia`), nro. operación, carga opcional de comprobante (imagen) y botón cancelar reserva | `comprador`, `organizador`, `admin` | `RF-16`, `RF-17`, `RF-23`, `RF-24`, `RF-27` |
| `/mis-entradas` | Portal "Mis Entradas": órdenes con badge de estado, descarga de boleta PDF, lista de tickets QR con modal QR a pantalla completa y botón "Descargar Ticket PDF" | `comprador`, `organizador`, `admin` | `RF-18`, `RF-19`, `RF-20`, `RF-25` |
| `/validador` | Módulo Móvil de Puerta: selector de evento activo, campo rápido / lector QR (entrada manual + cámara opcional con soporte fallback), panel instantáneo VERDE/ROJO y pestaña de **Asistencia en Vivo** (vendidas vs. ingresadas, % por zona, historial de check-ins) | `validador`, `admin` | `RF-21`, `RF-22` |
| `/dashboard` | Dashboard Ejecutivo: 6 tarjetas KPI (ingresos netos totales y mes, entradas vendidas, tasa de ocupación, eventos activos, reembolsos), gráfico de barras/líneas de últimos 6 meses y comparativas por evento y método de pago | `admin`, `organizador` | `RF-28`, `RF-29` |
| `/gestion/eventos` | Listado y creación de eventos (`borrador`, `publicado`, `agotado`, `finalizado`, `cancelado`), búsqueda, acciones rápidas de publicar/cancelar/eliminar (con aviso si tiene ventas) | `admin`, `organizador` | `RF-09`, `RF-11`, `RF-13` |
| `/gestion/eventos/:id` | Editor de evento + carga de portada + CRUD de Zonas (precio editable sin alterar órdenes previas) + pestaña de Asistencia en Vivo | `admin`, `organizador` | `RF-09`, `RF-10`, `RF-11`, `RF-12`, `RF-22` |
| `/gestion/pagos` | Listado de pagos con filtro por evento/método/estado, vista de voucher adjunto, descarga de boleta PDF y modal de **Reembolso** (solo `admin`, campo motivo obligatorio) | `admin`, `organizador` | `RF-23`, `RF-24`, `RF-25`, `RF-26` |
| `/gestion/cupones` | CRUD de códigos promocionales (porcentaje/fijo, vigencia, límite y usos actuales) | `admin`, `organizador` | `RF-27` |
| `/reportes` | Reportes filtrables (Ventas, Asistentes/Check-in, Reembolsos) por evento, rango de fechas y método de pago, con vista previa en tabla y botones **"Exportar Excel (.xlsx)"** y **"Exportar PDF"** | `admin`, `organizador` | `RF-30` |
| `/admin/usuarios` | Gestión de usuarios: crear organizadores/validadores/admins, editar, activar/desactivar y botón **"Desbloquear cuenta"** para cuentas en estado bloqueado | `admin` | `RF-04`, `RF-05`, `RF-06`, `RF-07` |
| `/admin/auditoria` | Visor de auditoría transversal filtrable por microservicio, acción y fechas | `admin` | `RF-08` |
| `/admin/configuracion` | Configuración de la productora/plataforma (nombre comercial, RUC, teléfono, dirección, correo y carga de logo) | `admin` | `RF-31` |

---

## 3. Componentes Compartidos Clave

1. **`AuthContext`:** gestiona sesión JWT en `localStorage`, ejecuta `GET /api/auth/me` al iniciar y ante cualquier `401` (ej. expiración por 30 min de inactividad o logout) limpia el token y redirige a `/login` con aviso en español.
2. **`Layout` / `Navbar`:** muestra enlaces dinámicos según `user.role`, logo/nombre de `platform_settings` y botón "Cerrar sesión" (`POST /api/auth/logout`).
3. **`StatusBadge`:** badges consistentes en español para estados de evento (`borrador`, `publicado`, `agotado`, `finalizado`, `cancelado`), orden (`pendiente_pago`, `pagada`, `expirada`, `cancelada`, `reembolsada`) y ticket (`emitido`, `usado`, `reembolsado`, `cancelado`).
4. **`Toast` / `Modal`:** feedback no intrusivo para confirmaciones, errores de negocio (`409`, `423`) y copiado de enlace.
5. **`format.js`:** utilidades centralizadas `formatCurrency(val)` (`S/ 150.00`), `formatDatePE(iso)` (`dd/mm/yyyy`) y `formatDateTimePE(iso)` (`dd/mm/yyyy HH:mm`, `America/Lima`).
