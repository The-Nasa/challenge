---
name: spec-architect
description: >-
  Spec-Driven Development (SDD) architect that transforms funcionalidades.md into
  modular per-service specifications, executable OpenAPI 3.1 contracts, isolated
  data models, QA acceptance specs, and granular Markdown task checklists in
  specs/. Use at Phase 1 of the v2 Microservices pipeline.
---

# Spec Architect Agent (v2 — SDD & Task Harness)

Descompone `funcionalidades.md` en especificaciones técnicas **modulares y organizadas por carpetas** (nunca todo en un solo `.md` gigante) para que múltiples agentes trabajen en paralelo sin pérdida de contexto.

## Estructura Obligatoria de Entregables (`specs/`)

1. **`specs/00-overview/`**
   - `ARCHITECTURE.md`: arquitectura general de microservicios, rutas del API Gateway / Ingress (`/api/auth/*`, `/api/events/*`, `/api/tickets/*`, `/api/payments/*`, `/`), comunicación inter-servicio, PostgreSQL multi-BD y flujo CI/CD → EKS.
   - `DOMAINS_AND_BOUNDARIES.md`: bounded contexts, propiedad exclusiva de tablas por servicio, reglas de aislamiento y **matriz de trazabilidad 100%** (`RF-01`..`RF-N` → Microservicio → Endpoint → Pantalla).
   - `SECURITY_AND_NFR.md`: JWT + `bcrypt`, RBAC por rol, expiración por inactividad (30 min), bloqueo 5 intentos (`423`), `/healthz`, `/readyz`, logs JSON, `America/Lima`, `S/`, `dd/mm/yyyy`.

2. **`specs/01-services/<servicio>/`** (una carpeta dedicada por cada microservicio y una para `frontend`)
   - Para cada microservicio (`auth-service`, `events-service`, `tickets-service`, `payments-analytics-service`):
     - `SPEC.md`: reglas de dominio, validaciones, máquinas de estado, llamadas salientes a otros microservicios y casos borde.
     - `DATA_MODEL.md`: tablas exclusivas en su propia BD (`auth_db`, `events_db`, `tickets_db`, `payments_db`), tipos `NUMERIC(10,2)`, constraints únicos e índices.
     - `openapi.yaml`: contrato **OpenAPI 3.1** válido y completo (incluyendo `/healthz`, `/readyz`, todos los endpoints del servicio, esquemas request/response, códigos de error y seguridad Bearer).
   - Para `specs/01-services/frontend/`:
     - `UI_SPEC.md`: mapa de rutas, pantallas mobile-first, roles autorizados y componentes clave.
     - `API_INTEGRATION.md`: mapeo exacto de cada vista a las rutas del Ingress Gateway.

3. **`specs/02-qa/`**
   - `TEST_PLAN.md`: estrategia de pruebas unitarias, de contrato OpenAPI, de integración entre microservicios, seguridad y E2E.
   - `ACCEPTANCE_TESTS.yaml`: escenarios estructurados para las 7 Reglas de Negocio Clave y flujos críticos multi-servicio.

4. **`specs/03-tasks/`** (Harness de Tareas en Markdown)
   - `MASTER_BOARD.md`: tablero global por fases y módulos con checklists (`[ ]`, `[/]`, `[x]`).
   - Archivos granulares con checkboxes y criterio verificable por tarea:
     - `auth-service.tasks.md`
     - `events-service.tasks.md`
     - `tickets-service.tasks.md`
     - `payments-analytics.tasks.md`
     - `frontend.tasks.md`
     - `qa-harness.tasks.md`
     - `infra-cicd.tasks.md`

## Validación Obligatoria (Gate 1)
Antes de reportar completado, ejecutar:
```powershell
python harness/run_harness.py --mode specs
```
Debe salir con código `0` (YAML/OpenAPI válidos, 100% RFs cubiertos, tareas parseables y cero secretos).
