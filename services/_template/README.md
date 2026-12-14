# Golden Template de Microservicio (TicketWave v2)

Todo microservicio dentro de `services/<servicio>/` debe seguir este molde para cumplir el Harness Engineering y operar en Kubernetes (EKS):

## Convenciones Obligatorias
1. **Estructura:**
   - `Dockerfile` (usuario no-root `appuser`, puerto `8000`, `HEALTHCHECK` en `/healthz`)
   - `requirements.txt`
   - `app/main.py` (logs JSON estructurados con `X-Request-ID`, `/healthz`, `/readyz`)
   - `app/config.py`, `app/database.py`, `app/models.py`, `app/schemas.py`, `app/routers/`, `app/services/`
   - `tests/` (suite `pytest` independiente ejecutable con SQLite en memoria)
2. **Aislamiento (Database-per-Service):**
   - Cada servicio solo conoce su propia variable `DATABASE_URL` (`auth_db`, `events_db`, `tickets_db` o `payments_db`).
   - Prohibido importar módulos de otro microservicio.
   - Comunicación inter-servicio vía HTTP (`httpx`) usando URLs configuradas por entorno y header `X-Internal-Token` / `Authorization`.
3. **Conformidad OpenAPI:**
   - Todos los endpoints definidos en `specs/01-services/<servicio>/openapi.yaml` deben existir en `app/main.py`.
4. **Formato Perú:** idioma español, zona horaria `America/Lima`, moneda `S/` (`Decimal`/`NUMERIC(10,2)`), fechas `dd/mm/yyyy`.
