# Seguridad y Requisitos No Funcionales (RNF) — TicketWave v2

Este documento especifica los controles obligatorios de seguridad, observabilidad, rendimiento y localización que deben cumplir los 4 microservicios y el Frontend SPA.

---

## 1. Autenticación, Contraseñas y Gestión de Sesiones

1. **Hashing de contraseñas (`bcrypt`):**
   - Toda contraseña se almacena exclusivamente como hash `bcrypt` (factor de costo `12`, vía `bcrypt` directo o `passlib[bcrypt]`).
   - Política mínima de contraseña: al menos **8 caracteres**, incluyendo letras y números.
   - Nunca se devuelve `password_hash` en respuestas API ni se registra en logs.
2. **JWT HS256 + Validación de Sesión en Servidor (RF-02):**
   - Claims obligatorios en el token JWT:
     - `sub`: `str(user_id)`
     - `jti`: UUID v4 único de la sesión (`user_sessions.jti`)
     - `role`: `admin` | `organizador` | `validador` | `comprador`
     - `email`: correo del usuario
     - `full_name`: nombre completo
     - `iat`, `exp` (TTL absoluto máximo: 8 horas)
   - **Expiración por inactividad (30 minutos) y revocación real en logout:**
     - `auth_db.user_sessions` almacena `jti`, `user_id`, `is_revoked`, `created_at`, `last_activity_at`.
     - En cada request autenticado en `auth-service`, `events-service`, `tickets-service` y `payments-analytics-service`:
       1. Se verifica firma y `exp` del JWT con `${JWT_SECRET_KEY}`.
       2. Se llama a `POST http://auth-service:8000/api/auth/internal/sessions/validate` con `X-Internal-Token` y `{ "jti": "..." }` (en pruebas unitarias aisladas de un solo servicio sin red, `SESSION_VALIDATION_MODE=local_jwt_only` permite probar RBAC localmente; en `docker-compose` y EKS el modo obligatorio es `SESSION_VALIDATION_MODE=remote`).
       3. Si la sesión está revocada (`is_revoked=True`) o `now - last_activity_at > 30 minutos`, `auth-service` responde `valid=False` y el microservicio receptor retorna **`401 Unauthorized`** con mensaje en español (`"Sesión expirada por inactividad o cerrada"`).
       4. Si es válida, `auth-service` refresca `last_activity_at = now` (sliding inactivity window).
3. **Bloqueo por Fuerza Bruta (RF-06):**
   - Cada intento fallido en `POST /api/auth/login` incrementa `failed_login_attempts`.
   - Al alcanzar **5 intentos fallidos consecutivos**, se establece `locked_until = now + 15 minutos` y se retorna **`423 Locked`** indicando los minutos restantes.
   - Todo intento mientras `locked_until > now` retorna `423 Locked` sin revelar si la contraseña ingresada coincidía.
   - Un login exitoso (o `POST /api/auth/users/{id}/unlock` por `admin`) reinicia `failed_login_attempts = 0` y `locked_until = null`.
4. **Recuperación de contraseña (RF-03):**
   - `POST /api/auth/forgot-password` genera un token aleatorio seguro (`secrets.token_urlsafe(32)`), almacena su hash SHA-256 en `password_reset_tokens` con vigencia de 30 minutos y `used_at = null`.
   - `POST /api/auth/reset-password` valida el token, actualiza `password_hash`, marca `used_at = now` (uso único) y revoca todas las sesiones activas del usuario.

---

## 2. Control de Acceso Basado en Roles (RBAC — RF-04)

El RBAC se ejecuta **siempre en el servidor** en cada microservicio. La UI oculta opciones según rol únicamente por UX, nunca como barrera de seguridad.

| Capacidad / Recurso | `admin` | `organizador` | `validador` | `comprador` | Público (sin login) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Catálogo público de eventos y detalle (`RF-14`) | Sí | Sí | Sí | Sí | **Sí** |
| Configuración comercial lectura (`GET /api/payments/settings`) | Sí | Sí | Sí | Sí | **Sí** |
| Gestión de usuarios y desbloqueo (`RF-05`) | **Sí** | No (`403`) | No (`403`) | No (`403`) | No (`401`) |
| Ver auditoría transversal (`RF-08`) | **Sí** | No (`403`) | No (`403`) | No (`403`) | No (`401`) |
| Crear/editar/publicar/eliminar eventos y zonas (`RF-09..13`) | **Sí (todos)** | **Sí (propios)** | No (`403`) | No (`403`) | No (`401`) |
| Crear orden de compra y ver "Mis Entradas" (`RF-15..20`) | Sí | Sí | No (`403`) | **Sí (solo propias)** | No (`401`) |
| Descargar ticket PDF / QR (`RF-19`) | Sí | Sí (sus eventos) | No (`403`) | **Sí (solo propios)** | No (`401`) |
| Check-in QR en puerta (`RF-21`) | **Sí** | No (`403`) | **Sí** | No (`403`) | No (`401`) |
| Panel de asistencia en vivo (`RF-22`) | **Sí** | **Sí (sus eventos)** | **Sí** | No (`403`) | No (`401`) |
| Registrar pago y subir voucher (`RF-23`, `RF-24`) | Sí | Sí | No (`403`) | **Sí (propias órdenes)** | No (`401`) |
| Ejecutar reembolso (`RF-26`) | **Sí** | No (`403`) | No (`403`) | No (`403`) | No (`401`) |
| Gestionar cupones (`RF-27`) | **Sí** | **Sí** | No (`403`) | No (`403`) | No (`401`) |
| Dashboard KPIs, gráficos y reportes Excel/PDF (`RF-28..30`) | **Sí** | **Sí (sus eventos)** | No (`403`) | No (`403`) | No (`401`) |
| Editar datos de productora/logo (`RF-31`) | **Sí** | No (`403`) | No (`403`) | No (`403`) | No (`401`) |

---

## 3. Seguridad de Endpoints Internos, Uploads y Datos

1. **Endpoints `/internal/*`:**
   - Todos los endpoints `/api/<svc>/internal/*` exigen el header `X-Internal-Token` igual a `os.getenv("INTERNAL_SERVICE_TOKEN")` usando comparación en tiempo constante (`hmac.compare_digest`). Si falta o es inválido, retornan **`403 Forbidden`**.
   - El Gateway Nginx y el Kubernetes Ingress **bloquean explícitamente** rutas externas hacia `^/api/[^/]+/internal/` retornando `403`, impidiendo exposición pública.
2. **Validación estricta de archivos subidos (Portadas, Vouchers, Logo):**
   - Tamaño máximo: **5 MB**.
   - Validación por **magic bytes** (NO confiar únicamente en la extensión o `Content-Type`):
     - PNG: `\x89PNG\r\n\x1a\n`
     - JPEG: `\xff\xd8\xff`
     - WEBP: `RIFF....WEBP`
   - Nombre sanitizado generado con UUID (`<uuid>.<ext>`) para evitar path traversal (`../`).
3. **Protección contra SQL Injection y XSS:**
   - 100% de consultas SQL mediante SQLAlchemy ORM o consultas parametrizadas (`text(...).bindparams(...)`).
   - Validación estricta de payloads mediante Pydantic v2 (`extra="forbid"` o campos explícitos).
   - Validación de formato Perú (RF-07): DNI `^\d{8}$`, celular `^\d{9}$`, correo válido RFC (`EmailStr`), montos con `Decimal` / `NUMERIC(10,2)`.
4. **Cero secretos en el repositorio:**
   - Validado automáticamente por `harness/check_secrets.py`.
   - En contenedores y Kubernetes, los secretos se inyectan exclusivamente por variables de entorno / Kubernetes `Secret`.
   - Todos los `Dockerfile` ejecutan con usuario no-root (`USER appuser`).

---

## 4. Requisitos No Funcionales (RNF)

| RNF | Requisito | Criterio de Verificación |
| :--- | :--- | :--- |
| **RNF-01 — Arquitectura de microservicios** | 4 microservicios + Frontend SPA, *Database-per-Service*, OpenAPI 3.1 verificable | `harness/check_boundaries.py` PASS + `harness/check_openapi.py --compare-code` PASS |
| **RNF-02 — Responsive mobile-first** | Experiencia fluida en móvil (375px+) para catálogo, "Mis Entradas" (QR) y validador en puerta | Tailwind mobile-first, targets táctiles `>= 44px`, sin desbordamiento horizontal |
| **RNF-03 — Rendimiento (< 2s)** | Pantallas principales y validación de QR responden en `< 2000 ms` | Índices en `tickets.qr_code`, `events.status`, `orders.buyer_user_id`; medición en QA Harness |
| **RNF-04 — Seguridad** | `bcrypt`, JWT + inactividad 30 min, RBAC servidor, bloqueo 5 intentos (`423`), magic bytes, SQLi, cero secretos | Tests unitarios + E2E de seguridad + `harness/check_secrets.py` PASS |
| **RNF-05 — Observabilidad K8s** | `/healthz` (liveness), `/readyz` (readiness con `SELECT 1` a su BD), logs JSON con `X-Request-ID` | Probes en Helm + `GET <URL>/api/<svc>/healthz` y `/readyz` → `200 OK` |
| **RNF-06 — Idioma y localización Perú** | Español, soles (`S/`), fechas `dd/mm/yyyy`, zona horaria `America/Lima` | Helper `ZoneInfo("America/Lima")`, formato `S/ 120.00`, fechas `dd/mm/yyyy` en API/PDF/UI |
