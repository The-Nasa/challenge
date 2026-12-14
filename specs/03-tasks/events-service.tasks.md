# Tareas — `events-service` (`services/events-service/`)

**Contrato:** `specs/01-services/events-service/{SPEC.md, DATA_MODEL.md, openapi.yaml}`  
**Base de Datos:** `events_db`

- [x] Crear estructura Golden Template en `services/events-service/` (`Dockerfile` con usuario no-root `appuser`, `requirements.txt`, `app/main.py`, `app/config.py`, `app/database.py`)
- [x] Implementar sondas `/healthz`, `/readyz`, `/api/events/healthz`, `/api/events/readyz` y middleware de logs JSON estructurados con `X-Request-ID`
- [x] Implementar modelos SQLAlchemy en `events_db` (`events`, `zones`) con tipos `NUMERIC(10,2)` y constraint único `(event_id, name)`
- [x] Implementar dependencia de autenticación JWT + validación remota de sesión con `auth-service` (`/api/auth/internal/sessions/validate`) y envío de auditoría (`/api/auth/internal/audit-logs`)
- [x] Implementar catálogo público sin login (`GET /api/events/public`, `GET /api/events/public/{event_id}`) con búsqueda por nombre/ciudad, filtros de categoría/fecha, disponibilidad en vivo y `share_path` (`RF-14`, sin WhatsApp)
- [x] Implementar CRUD de eventos (`GET/POST /api/events`, `GET/PUT/DELETE /api/events/{event_id}`, `PATCH /api/events/{event_id}/status`) respetando propiedad por `organizador` y bloqueo `409` al eliminar eventos con ventas/reservas (`RF-09`, `RF-11`, `RF-13`)
- [x] Implementar carga segura de imagen de portada (`POST /api/events/{event_id}/cover`, `GET /api/events/media/{filename}`) validando magic bytes PNG/JPEG/WEBP y tamaño <= 5 MB (`RF-09`)
- [x] Implementar CRUD de zonas (`POST/PUT/DELETE /api/events/{event_id}/zones*`) permitiendo editar precios sin afectar órdenes ya emitidas (`RF-10`, `RF-12`)
- [x] Implementar endpoints internos (`X-Internal-Token`) para reserva atómica (`/reserve`), confirmación (`/confirm-sale`), liberación (`/release` con protección si evento `finalizado`), sincronización automática `agotado`↔`publicado` y resumen (`/summary`)
- [x] Crear suite `pytest` completa en `services/events-service/tests/` cubriendo `RF-09`..`RF-14` y atomicidad de aforo; verificar 100% PASS + conformidad OpenAPI
