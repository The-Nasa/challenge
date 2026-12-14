# Modelo de Datos — `auth-service` (`auth_db`)

**Base de Datos Exclusiva:** `auth_db` (PostgreSQL 16 en Docker/EKS, SQLite `:memory:` en pruebas unitarias).  
**Propiedad:** Ningún otro microservicio puede conectarse ni consultar estas tablas.

---

## 1. Tabla `users`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador único del usuario |
| `full_name` | `VARCHAR(150)` | `NOT NULL` | Nombre completo |
| `dni` | `VARCHAR(8)` | `NOT NULL, UNIQUE` | DNI peruano (exactamente 8 dígitos) |
| `phone` | `VARCHAR(9)` | `NOT NULL, UNIQUE` | Celular peruano (exactamente 9 dígitos) |
| `email` | `VARCHAR(180)` | `NOT NULL, UNIQUE` | Correo electrónico en minúsculas |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Hash `bcrypt` |
| `role` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'comprador'` | Enum: `admin`, `organizador`, `validador`, `comprador` |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Cuenta habilitada/deshabilitada |
| `failed_login_attempts` | `INTEGER` | `NOT NULL, DEFAULT 0` | Contador de fallos consecutivos (RF-06) |
| `locked_until` | `TIMESTAMP WITH TIME ZONE` | `NULL` | Fecha/hora UTC hasta la cual está bloqueada (15 min) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de creación |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de última actualización |

**Índices:** `ix_users_email` (unique), `ix_users_dni` (unique), `ix_users_phone` (unique), `ix_users_role`.

---

## 2. Tabla `user_sessions`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador interno |
| `jti` | `VARCHAR(64)` | `NOT NULL, UNIQUE` | UUID único incluido en el claim `jti` del JWT |
| `user_id` | `INTEGER` | `NOT NULL, FOREIGN KEY (users.id) ON DELETE CASCADE` | Propietario de la sesión |
| `is_revoked` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | `TRUE` tras logout, reset de contraseña o expiración |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Inicio de sesión |
| `last_activity_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Última actividad para ventana de inactividad de 30 min (RF-02) |
| `revoked_at` | `TIMESTAMP WITH TIME ZONE` | `NULL` | Marca de tiempo de revocación |

**Índices:** `ix_user_sessions_jti` (unique), `ix_user_sessions_user_id`.

---

## 3. Tabla `password_reset_tokens`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador interno |
| `user_id` | `INTEGER` | `NOT NULL, FOREIGN KEY (users.id) ON DELETE CASCADE` | Usuario solicitante |
| `token_hash` | `VARCHAR(64)` | `NOT NULL, UNIQUE` | SHA-256 hexadecimal del token de un solo uso |
| `expires_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Vencimiento (+30 minutos) |
| `used_at` | `TIMESTAMP WITH TIME ZONE` | `NULL` | Marca de consumo (impide reutilización, RF-03) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha de emisión |

**Índices:** `ix_password_reset_tokens_hash` (unique), `ix_password_reset_tokens_user_id`.

---

## 4. Tabla `audit_logs`

| Columna | Tipo SQL | Constraints | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador del registro |
| `actor_user_id` | `INTEGER` | `NULL` | ID del usuario actor (null para intentos anónimos) |
| `actor_email` | `VARCHAR(180)` | `NULL` | Correo snapshot del actor |
| `actor_role` | `VARCHAR(20)` | `NULL` | Rol snapshot del actor |
| `service_name` | `VARCHAR(50)` | `NOT NULL` | Servicio origen (`auth-service`, `events-service`, `tickets-service`, `payments-analytics-service`) |
| `action` | `VARCHAR(80)` | `NOT NULL` | Acción ejecutada (ej. `EVENT_CREATED`, `PAYMENT_APPROVED`, `PAYMENT_REFUNDED`, `TICKET_CHECKIN`) |
| `entity_type` | `VARCHAR(50)` | `NOT NULL` | Entidad afectada (`user`, `event`, `zone`, `order`, `ticket`, `payment`, `coupon`, `settings`) |
| `entity_id` | `VARCHAR(64)` | `NULL` | ID de la entidad afectada |
| `details` | `TEXT` | `NULL` | JSON serializado con contexto (motivo de reembolso, cambio de estado, etc.) |
| `ip_address` | `VARCHAR(64)` | `NULL` | IP del cliente si está disponible |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | Fecha/hora exacta del evento |

**Índices:** `ix_audit_logs_created_at`, `ix_audit_logs_service_action (service_name, action)`, `ix_audit_logs_actor_user_id`.
