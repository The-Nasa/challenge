---
name: spec-to-url
description: >-
  End-to-end orchestrator workflow for the Spec-to-URL challenge. Takes
  funcionalidades.md as input and autonomously coordinates spec-architect,
  backend-builder, frontend-builder, qa-engineer (with fix-loop), and
  aws-deployer to deliver a verified live URL on AWS EC2.
---

# Spec-to-URL Master Orchestrator

Orquesta todo el ciclo autónomo desde un archivo `funcionalidades.md` hasta una **URL pública desplegada y verificada en AWS EC2**.

## Flujo de Ejecución

1. **Pre-vuelo (Preflight)**
   - Confirmar existencia y lectura de `funcionalidades.md`.
   - Verificar disponibilidad de Docker y estado de autenticación AWS (`aws sts get-caller-identity`). Si AWS no está autenticado aún, se pueden completar Fases 1–3 primero y pedir autenticación antes de Fase 4.

2. **Fase 1 — Especificaciones (`spec-architect`)**
   - Delegar a `spec-architect` la lectura de `funcionalidades.md` y creación de `specs/ARCHITECTURE.md`, `specs/DATA_MODEL.md`, `specs/API_CONTRACT.md` y `specs/TEST_PLAN.md`.
   - **Gate 1:** Revisar que el 100% de RF, RNF y reglas de negocio están cubiertos.

3. **Fase 2 — Construcción (`backend-builder` + `frontend-builder`)**
   - Delegar a `backend-builder` la implementación del backend, DB, PDF/Excel, backups, seguridad y `Dockerfile`.
   - Delegar a `frontend-builder` (en paralelo una vez definido `API_CONTRACT.md`) la SPA mobile-first en español.
   - Integrar el build multi-stage en `app/Dockerfile`.

4. **Fase 3 — QA y Auto-reparación (`qa-engineer`)**
   - Delegar a `qa-engineer` la creación y ejecución de pruebas unitarias, integración, reglas de negocio y smoke test en Docker.
   - **Fix Loop:** Si QA falla, enviar los logs exactos al builder correspondiente y re-ejecutar QA (máx. 5 iteraciones).
   - **Gate 2:** No avanzar a Fase 4 hasta que `qa/QA_REPORT.md` reporte 100% PASS.

5. **Fase 4 — Despliegue en AWS EC2 (`aws-deployer`)**
   - Delegar a `aws-deployer` la provisión con Terraform + despliegue Docker + Caddy HTTPS + verificación remota `/health`.
   - **Gate 3:** Verificar `200 OK` en la URL pública real.

6. **Entrega Final al Usuario**
   - Presentar la **URL pública lista para usar**, junto con enlaces breves a los artefactos de evidencia (`specs/`, `qa/QA_REPORT.md`, `deploy/DEPLOY_RESULT.md`).
