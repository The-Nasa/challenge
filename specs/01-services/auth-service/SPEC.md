# Especificación de Microservicio — `auth-service`

**Bounded Context:** Identidad, Autenticación, Sesiones, RBAC y Auditoría Transversal  
**Prefijo Público:** `/api/auth/*`  
**Base de Datos Exclusiva:** `auth_db`  
**Requisitos Funcionales Cubiertos:** `RF-01`, `RF-02`, `RF-03`, `RF-04`, `RF-05`, `RF-06`, `RF-07`, `RF-08`

---

## 1. Responsabilidades de Dominio

1. **Registro público de compradores y Login (`RF-01`, `RF-07`):**
   - `POST /api/auth/register` registra un usuario con rol fijo `comprador` (nunca acepta rol privilegiado en registro público).
   - Valida formato y unicidad estricta:
     - `dni`: exactamente 8 dígitos numéricos (`^\d{8}$`), único en `users`.
     - `phone`: exactamente 9 dígitos numéricos (`^\d{9}$`), único en `users`.
     - `email`: formato correo válido, normalizado en minúsculas y sin espacios, único en `users`.
     - `password`: mínimo 8 caracteres (con al menos 1 letra y 1 número), almacenado como hash `bcrypt`.
   - Si DNI, celular o correo ya existen, retorna `409 Conflict` especificando el campo duplicado en español.
   - Al registrarse exitosamente, crea una sesión activa en `user_sessions` y devuelve `{access_token, token_type: "bearer", expires_in_minutes: 30, user}` (HTTP `201`).
2. **Inicio de sesión y bloqueo por intentos fallidos (`RF-01`, `RF-06`):**
   - `POST /api/auth/login` verifica correo y contraseña.
   - Si el usuario está inactivo (`is_active=False`), retorna `403 Forbidden` (`"Cuenta desactivada por el administrador"`).
   - Si `locked_until` está en el futuro (`locked_until > now`), retorna inmediatamente **`423 Locked`** con `detail` indicando minutos restantes.
   - Si la contraseña falla:
     - Incrementa `failed_login_attempts += 1`.
     - Si `failed_login_attempts >= 5`, fija `locked_until = now + 15 minutos`, registra auditoría `AUTH_ACCOUNT_LOCKED` y retorna **`423 Locked`**.
     - En intentos 1..4 retorna `401 Unauthorized` (`"Credenciales inválidas"`).
   - Si la contraseña coincide: reinicia `failed_login_attempts = 0`, `locked_until = null`, inserta una nueva fila en `user_sessions` con `jti = uuid4()`, emite JWT HS256 y registra auditoría `AUTH_LOGIN`.
3. **Sesiones, revocación real e inactividad de 30 min (`RF-02`):**
   - `POST /api/auth/logout` marca `user_sessions.is_revoked = True` y `revoked_at = now` para el `jti` actual y registra auditoría `AUTH_LOGOUT`.
   - `POST /api/auth/internal/sessions/validate` (header `X-Internal-Token`) recibe `{ "jti": "..." }` y valida:
     - Existe la sesión y `is_revoked == False`.
     - El usuario asociado existe y `is_active == True`.
     - `(now - last_activity_at) <= timedelta(minutes=SESSION_INACTIVITY_MINUTES)` (default `30`).
     - Si expiró por inactividad, marca `is_revoked = True` y retorna `{ "valid": false, "reason": "session_inactive" }`.
     - Si es válida, actualiza `last_activity_at = now` y retorna `{ "valid": true, "user_id": ..., "role": ..., "full_name": ..., "email": ... }`.
4. **Recuperación de contraseña de un solo uso (`RF-03`):**
   - `POST /api/auth/forgot-password` recibe `{ "email": "..." }`. Si el correo existe y está activo, genera un token seguro (`secrets.token_urlsafe(32)`), guarda su `SHA-256` en `password_reset_tokens` con expiración de 30 minutos y retorna `200 OK`. En entorno demo/testing (`EXPOSE_RESET_TOKEN=true`, default `true` en entornos sin SMTP), incluye `reset_token` en la respuesta para permitir flujo completo sin servidor SMTP externo.
   - `POST /api/auth/reset-password` recibe `{ "token": "...", "new_password": "..." }`. Valida que el hash exista, `used_at IS NULL` y `expires_at > now`; actualiza `password_hash`, marca `used_at = now`, revoca todas las sesiones activas del usuario y registra auditoría `AUTH_PASSWORD_RESET`. Un segundo intento con el mismo token retorna `400 Bad Request` (`"Token inválido o ya utilizado"`).
5. **Administración de usuarios (`RF-04`, `RF-05`, `RF-07`):**
   - Solo `admin` accede a `/api/auth/users*`.
   - Puede listar (con filtros `role`, `is_active`, `search`), crear usuarios con cualquier rol (`admin`, `organizador`, `validador`, `comprador`), editar datos/rol/estado y desbloquear cuentas (`POST /api/auth/users/{user_id}/unlock`).
   - Al desactivar un usuario (`is_active=False`), se revocan automáticamente todas sus sesiones activas.
   - Un `admin` no puede desactivarse a sí mismo (`400 Bad Request`).
6. **Auditoría transversal (`RF-08`):**
   - `POST /api/auth/internal/audit-logs` (header `X-Internal-Token`) permite que `events-service`, `tickets-service` y `payments-analytics-service` inserten eventos auditables en `auth_db.audit_logs`.
   - `GET /api/auth/audit-logs` (solo `admin`) lista registros ordenados de más reciente a más antiguo con filtros por `service_name`, `action`, `entity_type`, `actor_user_id`, `date_from`, `date_to`, `limit`, `offset`.

---

## 2. Bootstrap Idempotente de Administrador Inicial

Al iniciar `auth-service` (en lifespan), si `SEED_ADMIN_EMAIL` está configurado (o por defecto en modo inicialización `admin@ticketwave.pe` con contraseña provista por variable de entorno `SEED_ADMIN_PASSWORD`, default solo en dev local si se indica), crea el usuario administrador inicial de manera idempotente (sin sobrescribir si ya existe).

---

## 3. Reglas de Error y Casos Borde

- `400 Bad Request`: token de recuperación expirado o ya usado; intento del admin de desactivarse a sí mismo.
- `401 Unauthorized`: credenciales inválidas, JWT ausente/inválido, sesión revocada o expirada por 30 min de inactividad.
- `403 Forbidden`: rol insuficiente, cuenta inactiva o `X-Internal-Token` inválido en `/api/auth/internal/*`.
- `404 Not Found`: usuario no encontrado.
- `409 Conflict`: correo, DNI o celular duplicado.
- `422 Unprocessable Entity`: formato de DNI (!= 8 dígitos), celular (!= 9 dígitos), email inválido o contraseña débil.
- `423 Locked`: cuenta bloqueada 15 minutos por 5 intentos fallidos consecutivos de login.

---

## 4. Llamadas Salientes

- `auth-service` es un servicio hoja: **no realiza llamadas HTTP salientes** a otros microservicios, eliminando dependencias circulares.
