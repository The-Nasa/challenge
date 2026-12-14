---
name: spec-to-url
description: >-
  End-to-end v2 Master Orchestrator workflow for the Cloud-Native Microservices
  Spec-to-URL challenge. Takes funcionalidades.md and orchestrates SDD, parallel
  microservice builds, Harness QA with self-healing loop, Terraform/Helm/CI-CD,
  and verified deployment to Amazon EKS.
---

# Spec-to-URL Master Orchestrator (v2 — Microservicios + Harness + EKS)

Orquesta todo el ciclo autónomo desde `funcionalidades.md` hasta una **URL pública verificada en Amazon EKS**, usando **Harness Engineering** y **Spec-Driven Development** como columnas vertebrales.

## Fases y Compuertas

1. **Fase 0 — Fábrica y Harness:** reglas `AGENTS.md`, skills v2, scripts `harness/`, y Golden Template `services/_template/`.
2. **Fase 1 — SDD (`spec-architect`):** generar specs modulares (`specs/00-overview/`, `01-services/`, `02-qa/`, `03-tasks/`). **Gate 1:** `python harness/run_harness.py --mode specs`.
3. **Fase 2 — Construcción Paralela (`service-builder` x4 + `frontend-builder`):** implementar los 4 microservicios y el frontend en paralelo respetando sus contratos `openapi.yaml` y actualizar sus `.tasks.md`.
4. **Fase 3 — Harness QA y Auto-Reparación (`qa-harness`):** ejecutar `python harness/run_harness.py --mode full` (contratos, boundaries, secretos, tareas, unit tests y `docker compose` E2E). Si falla, bucle de corrección (máx. 5 ciclos). **Gate 2:** `qa/QA_REPORT.md` 100% PASS.
5. **Fase 4 — Plataforma IaC, Helm y CI/CD (`platform-eks-deployer`):** Terraform 2 capas, Helm Chart, GitHub Actions CI/CD, `up.ps1`/`destroy.ps1` y Pull Request hacia `main`.
6. **Fase 5 — Despliegue Real en AWS EKS, Gate 3 y Teardown:** desplegar en EKS real (`us-east-2`, `eks-admin`), verificar URL pública + `/healthz` + E2E remoto, documentar `deploy/DEPLOY_RESULT.md` y destruir cuando el usuario indique para mantener costo \$0 hasta la presentación.
