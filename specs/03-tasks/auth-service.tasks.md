# Tareas — `auth-service` (`services/auth-service/`)

**Contrato:** `specs/01-services/auth-service/{SPEC.md, DATA_MODEL.md, openapi.yaml}`  
**Base de Datos:** `auth_db`

- [x] Crear estructura Golden Template en `services/auth-service/` (`Dockerfile` con usuario no-root `appuser`, `requirements.txt`, `app/main.py`, `app/config.py`, `app/database.py`)
- [x] Implementar sondas `/healthz`, `/readyz`, `/api/auth/healthz`, `/api/auth/readyz` y middleware de logs JSON estructurados con `X-Request-ID` y zona horaria `America/Lima`
- [x] Implementar modelos SQLAlchemy en `auth_db` (`users`, `user_sessions`, `password_reset_tokens`, `audit_logs`) y bootstrap idempotente del usuario `admin` inicial
- [x] Implementar `POST /api/auth/register` y `POST /api/auth/login` con `bcrypt`, validación estricta de DNI (8 dígitos), celular (9 dígitos) y correo único (`RF-01`, `RF-07`)
- [x] Implementar bloqueo temporal de 15 minutos tras 5 intentos fallidos consecutivos devolviendo HTTP `423 Locked` (`RF-06`)
- [x] Implementar `POST /api/auth/logout` con revocación real en `user_sessions` y `POST /api/auth/internal/sessions/validate` verificando inactividad de 30 minutos (`RF-02`)
- [x] Implementar `POST /api/auth/forgot-password` y `POST /api/auth/reset-password` con token SHA-256 de un solo uso y revocación de sesiones previas (`RF-03`)
- [x] Implementar CRUD de administración de usuarios (`GET/POST /api/auth/users`, `GET/PATCH /api/auth/users/{user_id}`, `POST /api/auth/users/{user_id}/unlock`) restringido a `admin` (`RF-04`, `RF-05`)
- [x] Implementar auditoría transversal (`POST /api/auth/internal/audit-logs`, `GET /api/auth/audit-logs`, `GET /api/auth/internal/users/{user_id}`) protegida con `X-Internal-Token` / rol `admin` (`RF-08`)
- [x] Crear suite `pytest` completa en `services/auth-service/tests/` (SQLite `:memory:`) cubriendo `RF-01`..`RF-08` y verificar 100% PASS + conformidad OpenAPI (`check_openapi.py --compare-code`)
