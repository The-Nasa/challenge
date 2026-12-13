# Arquitectura Técnica — Sistema de Gestión de Pensión de Comidas

## 1. Visión General

Sistema web full-stack mobile-first para la administración integral de un negocio de comidas por suscripción ("pensión"), cubriendo los 10 módulos funcionales (`RF-01` a `RF-51`), los 5 requisitos no funcionales y las 6 reglas de negocio críticas definidas en `funcionalidades.md`.

El sistema se empaqueta en un **único contenedor Docker** (compilación multi-etapa: React/Vite compilado y servido estáticamente por FastAPI en el puerto `8000`) con persistencia en SQLite en modo WAL montado en `/data`, desplegado en AWS EC2 (`us-east-2`) detrás de Caddy con HTTPS automático vía `sslip.io`.

---

## 2. Stack Tecnológico

### 2.1 Backend
| Componente | Tecnología / Versión | Propósito |
|---|---|---|
| Lenguaje | Python 3.12 | Runtime principal |
| Framework API | FastAPI `>=0.115,<1.0` + Uvicorn | API REST, validación, OpenAPI, servido SPA |
| ORM | SQLAlchemy `>=2.0,<3.0` | Consultas parametrizadas (protección anti-SQLi), modelos ORM |
| Base de datos | SQLite 3 (WAL mode, `foreign_keys=ON`, `busy_timeout=5000`) | Persistencia transaccional liviana en volumen `/data/pension.db` |
| Validación | Pydantic v2 + `email-validator` | Validación estricta de esquemas y formatos (DNI, celular, RUC, montos `Decimal`) |
| Seguridad | `bcrypt` (coste 12), `PyJWT` (HS256), `hashlib` (SHA-256) | Hashing de contraseñas, JWT + sesiones server-side (`user_sessions`), tokens de recuperación |
| PDF | `reportlab` | Recibos de pago (`RF-27`) y exportación de reportes PDF (`RF-48`) |
| Excel | `openpyxl` | Exportación de reportes `.xlsx` (`RF-48`) |
| Uploads | `python-multipart` | Subida de comprobantes de pago (`RF-24`) y logo del negocio (`RF-49`) |
| Zona horaria | `zoneinfo` + `tzdata` (`America/Lima`) | Fechas operativas, vencimientos, backups y entregas en hora de Perú (UTC-5) |
| Testing | `pytest`, `httpx`, `pytest-cov` | Pruebas unitarias, integración API y reglas de negocio |

### 2.2 Frontend
| Componente | Tecnología / Versión | Propósito |
|---|---|---|
| Framework | React 18 + Vite 5 | SPA rápida (< 3s de carga) |
| Estilos | Tailwind CSS 3 | Diseño responsive mobile-first (uso en ruta de entregas) |
| Enrutamiento | React Router v6 | Rutas protegidas por rol + ruta pública `/menu-hoy` |
| Gráficos | Recharts | Gráfico de ingresos de los últimos 6 meses (`RF-44`) |
| Iconos | Lucide React | Iconografía consistente y liviana |
| Idioma y formato | 100% Español (`es-PE`), Moneda `S/`, Fechas `dd/mm/yyyy` | Cumplimiento estricto del RNF de idioma y formato |

### 2.3 Infraestructura y Despliegue (AWS EC2)
| Componente | Tecnología | Configuración |
|---|---|---|
| IaC | Terraform (`infra/terraform/`) | Región `us-east-2`, perfil AWS CLI `eks-admin` |
| Cómputo | AWS EC2 `t3.micro` (Ubuntu 24.04 LTS o Amazon Linux 2023) | 20 GB EBS gp3 para Docker y `/data` persistente |
| Red / Firewall | Security Group dedicado | Puertos entrantes: `22/tcp` (SSH), `80/tcp` (HTTP -> redirect), `443/tcp` (HTTPS) |
| Proxy inverso + TLS | Caddy 2 (Docker) | Certificado automático Let's Encrypt sobre `<ip-con-guiones>.sslip.io`, proxy a `app:8000` |
| Orquestación en EC2 | Docker Compose (`docker-compose.prod.yml`) | Contenedor `app` + contenedor `caddy` + volumen persistente `/opt/pension/data:/data` |

---

## 3. Estructura de Carpetas del Proyecto

```text
challenge/
├── AGENTS.md
├── funcionalidades.md
├── .gitignore
├── specs/
│   ├── ARCHITECTURE.md
│   ├── DATA_MODEL.md
│   ├── API_CONTRACT.md
│   └── TEST_PLAN.md
├── app/
│   ├── .env.example
│   ├── Dockerfile                 # Multi-stage: Node 20 (build frontend) -> Python 3.12 (FastAPI + static)
│   ├── docker-compose.yml         # Desarrollo y smoke test local
│   ├── docker-compose.prod.yml    # Producción EC2 con Caddy HTTPS
│   ├── Caddyfile                  # Reverse proxy automático sslip.io
│   ├── backend/
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── __init__.py
│   │       ├── main.py            # FastAPI app, lifespan (seed, backup scheduler), /health, SPA mount
│   │       ├── config.py          # Settings desde variables de entorno
│   │       ├── database.py        # Engine SQLite WAL, SessionLocal, Base, PRAGMAs
│   │       ├── models.py          # Modelos SQLAlchemy 2.x (todas las tablas de DATA_MODEL.md)
│   │       ├── schemas.py         # Esquemas Pydantic v2 (requests, responses, validaciones)
│   │       ├── security.py        # bcrypt, PyJWT, validación de sesión server-side, RBAC dependencies
│   │       ├── utils/
│   │       │   ├── __init__.py
│   │       │   ├── time_utils.py  # America/Lima helpers, format_date_pe, service_days math
│   │       │   ├── pdf_utils.py   # Generación de recibos y reportes PDF con ReportLab
│   │       │   ├── excel_utils.py # Generación de reportes .xlsx con OpenPyXL
│   │       │   ├── whatsapp.py    # Construcción de enlaces wa.me prearmados (cobranza, renovación, menú)
│   │       │   └── backup.py      # Backup consistente SQLite (.backup()) + retención 14 días + scheduler
│   │       ├── services/
│   │       │   ├── __init__.py
│   │       │   ├── audit_service.py        # Registro de auditoría RF-50
│   │       │   ├── subscription_service.py # Reglas 1, 6, renovación, cambio de plan prorrateado, estado moroso
│   │       │   ├── payment_service.py      # Reglas 3, 4, 5, activación automática, saldo a favor, anulación
│   │       │   └── delivery_service.py     # Regla 2, lista automática diaria, política reponer/descontar
│   │       └── routers/
│   │           ├── __init__.py
│   │           ├── health.py
│   │           ├── auth.py
│   │           ├── users.py
│   │           ├── clients.py
│   │           ├── plans.py
│   │           ├── subscriptions.py
│   │           ├── payments.py
│   │           ├── menus.py
│   │           ├── deliveries.py
│   │           ├── notifications.py
│   │           ├── dashboard.py
│   │           ├── reports.py
│   │           ├── business.py
│   │           ├── audit.py
│   │           └── backups.py
│   └── frontend/
│       ├── package.json
│       ├── vite.config.js
│       ├── tailwind.config.js
│       ├── postcss.config.js
│       ├── index.html
│       └── src/
│           ├── main.jsx
│           ├── App.jsx            # Router + AuthContext + ProtectedRoute por rol
│           ├── api/
│           │   └── client.js      # Fetch wrapper con JWT, manejo automático 401 (sesión expirada)
│           ├── utils/
│           │   └── format.js      # formatCurrency (S/), formatDate (dd/mm/yyyy), status badges
│           ├── components/
│           │   ├── Layout.jsx     # Sidebar desktop + bottom/drawer nav mobile-first
│           │   ├── Modal.jsx
│           │   ├── StatusBadge.jsx
│           │   └── Toast.jsx
│           └── pages/
│               ├── LoginPage.jsx
│               ├── ForgotPasswordPage.jsx
│               ├── ResetPasswordPage.jsx
│               ├── PublicMenuPage.jsx       # /menu-hoy (sin auth, compartir WhatsApp)
│               ├── DashboardPage.jsx        # RF-43, RF-44, RF-40 (Admin)
│               ├── DeliveriesPage.jsx       # RF-34..RF-39 (Admin + Operador, mobile-first)
│               ├── ClientsPage.jsx          # RF-07..RF-11 (Admin CRUD, Operador lectura)
│               ├── ClientDetailPage.jsx     # RF-10 (ficha completa + acciones)
│               ├── PlansPage.jsx            # RF-12..RF-15 (Admin)
│               ├── SubscriptionsPage.jsx    # RF-16..RF-21 (Admin)
│               ├── PaymentsPage.jsx         # RF-22..RF-29 (Admin + pestaña Morosos)
│               ├── MenuPage.jsx             # RF-30..RF-33 (Admin edición, Operador consulta)
│               ├── ReportsPage.jsx          # RF-45..RF-48 (Admin + descargas PDF/Excel)
│               ├── UsersPage.jsx            # RF-04..RF-05 (Admin)
│               └── SettingsPage.jsx         # RF-49..RF-51 (Datos negocio, Auditoría, Backups)
├── qa/
│   ├── tests/                     # Suite pytest completa (unit, integration, business rules, security, E2E)
│   └── QA_REPORT.md
├── infra/
│   └── terraform/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       └── user_data.sh
└── deploy/
    └── DEPLOY_RESULT.md
```

---

## 4. Estrategia de Seguridad

### 4.1 Contraseñas y Hashing
- Todas las contraseñas se almacenan únicamente como hash `bcrypt` con factor de coste `12` (`bcrypt.hashpw` / `bcrypt.checkpw`).
- Longitud mínima de contraseña: 8 caracteres.
- Prohibido registrar contraseñas, tokens JWT o secretos en logs.

### 4.2 Autenticación JWT + Sesiones Server-Side (`RF-01`, `RF-02`)
- Al autenticar correctamente (`POST /api/v1/auth/login`):
  1. Se crea una fila en `user_sessions` con `id` (UUID v4), `user_id`, `created_at` (UTC), `last_activity_at` (UTC), `expires_at = last_activity_at + 30 min`, `revoked_at = NULL`.
  2. Se emite un JWT firmado con `HS256` y `JWT_SECRET_KEY` que contiene `sub` (`user_id`), `sid` (`session_id`), `role`, `iat`, `exp` (máximo absoluto 8 horas).
- En cada petición protegida:
  1. Se valida firma y expiración del JWT.
  2. Se consulta `user_sessions` por `sid`. Si no existe, está revocada (`revoked_at IS NOT NULL`) o `now_utc > expires_at`, se responde **`401 Unauthorized`** (`code: "SESSION_EXPIRED"`).
  3. Se verifica `user.is_active == True`; si fue desactivado (`RF-05`), se responde **`401 Unauthorized`**.
  4. **Renovación deslizante de inactividad:** se actualiza `last_activity_at = now_utc` y `expires_at = now_utc + timedelta(minutes=SESSION_INACTIVITY_MINUTES)` (por defecto `30`).
- En `POST /api/v1/auth/logout`: se marca `revoked_at = now_utc`. El token queda inmediatamente invalidado en el servidor.

### 4.3 Bloqueo Temporal por Intentos Fallidos (`RF-06`)
- Cada intento fallido de contraseña sobre un usuario existente incrementa `users.failed_login_attempts`.
- Si `failed_login_attempts >= 5`, se establece `users.locked_until = now_utc + 15 minutos` y se retorna **`423 Locked`** con `code: "ACCOUNT_LOCKED"` y la hora de desbloqueo.
- Mientras `locked_until > now_utc`, cualquier intento de login retorna `423 Locked` de inmediato sin validar la contraseña.
- Al expirar el plazo de 15 minutos y autenticarse con éxito, se resetean `failed_login_attempts = 0` y `locked_until = NULL`.

### 4.4 Recuperación de Contraseña (`RF-03`)
- `POST /api/v1/auth/forgot-password` genera un token aleatorio criptográfico (`secrets.token_urlsafe(32)`), almacena **solo su hash SHA-256** en `password_reset_tokens` con expiración de 30 minutos (`expires_at = now_utc + 30 min`, `used_at = NULL`).
- **Entrega por correo SMTP opcional:**
  - Si `SMTP_HOST` está configurado, se envía correo HTML/texto vía `smtplib` usando `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` con el enlace `{APP_PUBLIC_URL}/reset-password?token={raw_token}`.
  - Si `SMTP_HOST` está vacío (entorno local, QA o demo sin SMTP), el backend registra el enlace en log (nivel INFO, sin exponer hashes de DB) y retorna `demo_reset_token: "<raw_token>"` (cuando el correo existe) para permitir pruebas E2E completas y demostración funcional sin dependencia externa. Si el correo no existe, responde igualmente `200 OK` con mensaje genérico y `demo_reset_token: null`.
- `POST /api/v1/auth/reset-password` valida hash, expiración y no uso previo; actualiza `password_hash`, marca `used_at = now_utc`, limpia `failed_login_attempts`/`locked_until` y revoca todas las sesiones activas del usuario.

### 4.5 Control de Acceso Basado en Roles (RBAC — `RF-04`, `RF-05`)
| Rol | Alcance permitido | Restricciones |
|---|---|---|
| `admin` | Acceso completo a los 10 módulos (usuarios, clientes, planes, suscripciones, pagos, menús, entregas, notificaciones, dashboard, reportes, configuración, auditoría, backups). | No puede desactivarse a sí mismo ni eliminar el último admin activo. |
| `operador` | Login/logout/perfil propio; consulta solo lectura de clientes (`GET /clients`, `GET /clients/{id}`); operación completa de entregas (`GET/PATCH /deliveries*`); consulta solo lectura del menú (`GET /menus/today`, `GET /menus/week`). | **`403 Forbidden`** en gestión de usuarios, creación/edición/desactivación de clientes, planes, suscripciones, pagos, creación/edición de menús, notificaciones de cobranza, dashboard financiero, reportes/exportaciones, configuración, auditoría y backups. |

### 4.6 Protección contra Inyección SQL, XSS y Uploads Maliciosos
- **Anti-SQLi:** 100% de consultas mediante SQLAlchemy ORM / expresiones parametrizadas (`bindparam`). Prohibida toda concatenación de strings en SQL.
- **Validación en servidor:** Todos los inputs validados con Pydantic v2 (longitudes, regex de DNI/celular/RUC, rangos de montos `> 0`, fechas válidas, enums cerrados).
- **Uploads seguros (`RF-24`, `RF-49`):**
  - Solo extensiones y MIME permitidos: `image/jpeg`, `image/png`, `image/webp`.
  - Validación de cabecera de bytes (magic bytes JPEG/PNG/WEBP) además del `Content-Type`.
  - Tamaño máximo: `5 MB` para comprobantes de pago, `2 MB` para logo del negocio.
  - Renombrado obligatorio a `<uuid>.<ext>` (prevención de path traversal y sobreescritura).
  - Los comprobantes se sirven mediante endpoint autenticado (`GET /api/v1/payments/{id}/voucher`).
- **Cabeceras de seguridad:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin` (y HSTS en Caddy sobre HTTPS).

---

## 5. Variables de Entorno (`.env.example`)

```env
APP_ENV=production
APP_PUBLIC_URL=http://localhost:8000
DATABASE_URL=sqlite:////data/pension.db
DATA_DIR=/data
JWT_SECRET_KEY=CAMBIAR_POR_SECRETO_ALEATORIO_MIN_32_CHARS
SESSION_INACTIVITY_MINUTES=30
LOGIN_MAX_ATTEMPTS=5
LOGIN_LOCKOUT_MINUTES=15
TIMEZONE=America/Lima

# Seed inicial (solo se aplica si la tabla users está vacía)
SEED_ADMIN_EMAIL=admin@pension.local
SEED_ADMIN_PASSWORD=Admin123!
SEED_ADMIN_NAME=Administrador Principal

# SMTP opcional para RF-03 (si SMTP_HOST está vacío, activa modo fallback demo_reset_token)
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASS=
SMTP_FROM=no-reply@pension.local

# Backups automáticos (RF-51)
BACKUP_ENABLED=true
BACKUP_HOUR_LIMA=2
BACKUP_RETENTION_DAYS=14
```

> **Regla de seguridad:** En el contenedor productivo de AWS EC2, `JWT_SECRET_KEY` se genera aleatoriamente (`openssl rand -hex 32`) en tiempo de aprovisionamiento y nunca se versiona en Git.

---

## 6. Zona Horaria, Idioma, Moneda y Respaldos

### 6.1 Zona Horaria (`America/Lima`)
- Toda fecha operativa (`today_lima()`, `now_lima()`) utiliza `ZoneInfo("America/Lima")`.
- Fechas puras (`start_date`, `end_date`, `delivery_date`, `menu_date`, `payment_date`) se almacenan en formato ISO `YYYY-MM-DD` en SQLite y se formatean en UI, PDF y Excel como **`dd/mm/yyyy`**.
- Timestamps (`created_at`, `delivered_at`, `voided_at`, `last_activity_at`) se almacenan en UTC ISO-8601 y se muestran al usuario en hora `America/Lima` (`dd/mm/yyyy HH:mm`).

### 6.2 Moneda e Idioma
- Todos los montos usan `Decimal` en Python y `NUMERIC(10, 2)` en SQLite, con redondeo bancario/comercial `ROUND_HALF_UP` a 2 decimales.
- Formato de presentación: `S/ 150.00`.
- Interfaz, validaciones, mensajes de error, recibos PDF, reportes Excel/PDF y textos WhatsApp 100% en español.

### 6.3 Copias de Seguridad Automáticas Diarias (`RF-51`)
- Un task en segundo plano en el `lifespan` de FastAPI ejecuta el respaldo automático:
  1. Al arrancar la app, si `BACKUP_ENABLED=true` y no existe un backup para la fecha Lima actual, crea uno inmediatamente.
  2. Diariamente a las `02:00 America/Lima` ejecuta `sqlite3.Connection.backup()` hacia `/data/backups/pension_backup_YYYYMMDD_HHMMSS.db` (snapshot consistente en caliente sin bloquear WAL).
  3. Purga automáticamente backups antiguos conservando los últimos `14` archivos (`BACKUP_RETENTION_DAYS`).
- El administrador puede consultar el historial de respaldos (`GET /api/v1/backups`), disparar un respaldo manual inmediato (`POST /api/v1/backups/run`) y descargar un respaldo (`GET /api/v1/backups/{filename}/download`).

---

## 7. Salud del Servicio (`/health`) y Rendimiento

### 7.1 Endpoint `/health` (RNF Disponibilidad)
- `GET /health` sin autenticación.
- Ejecuta `SELECT 1` sobre SQLite y verifica acceso de escritura/lectura al directorio `/data`.
- Respuesta `200 OK`:
  ```json
  {
    "status": "ok",
    "database": "connected",
    "timezone": "America/Lima",
    "server_time": "13/12/2026 11:30:00",
    "version": "1.0.0"
  }
  ```
- Si la base de datos falla, retorna `503 Service Unavailable`.

### 7.2 Rendimiento (< 3 segundos)
- Índices SQLite en todas las columnas de búsqueda y filtro (`dni`, `phone`, `status`, `end_date`, `delivery_date`, `payment_date`, `menu_date`, `entity_type`).
- SQLite configurado con `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;`.
- Frontend compilado con Vite (bundle minificado + code splitting + compresión gzip en Caddy / FastAPI GZipMiddleware).
- Consultas paginadas en listados extensos y agregaciones SQL directas para Dashboard y Reportes.

---

## 8. Mapa de Pantallas (Frontend Mobile-First)

| Ruta Frontend | Acceso | Módulos / RFs cubiertos | Descripción UX |
|---|---|---|---|
| `/login` | Público | RF-01, RF-06 | Inicio de sesión con correo y contraseña, aviso de cuenta bloqueada |
| `/forgot-password` | Público | RF-03 | Solicitud de recuperación de contraseña (muestra enlace/token en modo demo si no hay SMTP) |
| `/reset-password` | Público | RF-03 | Restablecimiento de contraseña con token |
| `/menu-hoy` | Público | RF-33 | Tarjeta limpia mobile-first del menú del día + botón "Compartir por WhatsApp" |
| `/` (Dashboard) | Admin | RF-43, RF-44, RF-40 | 5 tarjetas KPI, gráfico Recharts 6 meses, panel de alertas por vencer/vencidas con botones `wa.me` |
| `/entregas` | Admin, Operador | RF-34..RF-39 | Vista principal mobile-first para ruta: selector fecha, filtro/orden por zona, botones grandes táctiles (Entregada / No entregada + motivo + política / Reprogramada), observaciones de alergias destacadas |
| `/clientes` | Admin (CRUD), Operador (lectura) | RF-07..RF-11 | Buscador por nombre/DNI/celular, filtros (Todos, Activo, Suspendido, Moroso, Inactivo), modal alta/edición |
| `/clientes/:id` | Admin, Operador (lectura) | RF-10, RF-16..RF-29, RF-39, RF-41, RF-42 | Ficha integral: datos, saldo a favor, deuda pendiente, plan actual + acciones (Asignar, Renovar 1 clic, Suspender, Cambiar plan, Registrar pago), pestañas Pagos y Entregas, botones WhatsApp |
| `/planes` | Admin | RF-12..RF-15 | CRUD de planes (semanal/quincenal/mensual, L-V/L-S, comidas incluidas), activar/desactivar |
| `/suscripciones` | Admin | RF-16..RF-21 | Listado con filtros por estado (6 estados), acciones de renovación 1 clic, suspensión con cálculo de días, cambio de plan con vista previa de prorrateo, cancelación |
| `/pagos` | Admin | RF-22..RF-29, RF-41 | Pestañas: "Historial de pagos" (registrar pago, subir/ver comprobante, descargar recibo PDF, anular con motivo) y "Morosos" (ordenados por días de atraso + botón WhatsApp cobranza) |
| `/menu` | Admin (CRUD), Operador (lectura) | RF-30..RF-33 | Planificador semanal (Lun–Dom), botón "Copiar semana anterior", botón "Vista pública / Compartir WhatsApp" |
| `/reportes` | Admin | RF-45..RF-48 | 3 pestañas: Pagos (rango + método), Deudas pendientes, Entregas (periodo). Botones de descarga `.xlsx` y `.pdf` |
| `/usuarios` | Admin | RF-04, RF-05 | Gestión de usuarios operadores y administradores (crear, editar, activar/desactivar) |
| `/configuracion` | Admin | RF-49, RF-50, RF-51 | 3 pestañas: Datos del negocio + subida de logo, Registro de auditoría filtrable, Copias de seguridad (listar, ejecutar ahora, descargar) |
