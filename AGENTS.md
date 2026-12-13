# Spec-to-URL Autonomous Software Factory

Este repositorio implementa una **fábrica autónoma multi-agente**: recibe únicamente un archivo de requerimientos funcionales (`funcionalidades.md`) y ejecuta de punta a punta las fases de **Especificación → Construcción → QA con auto-reparación → Despliegue en AWS EC2**, entregando al final una **URL pública verificada**.

## Equipo de Agentes

1. **`spec-architect`** (`.agents/skills/spec-architect/SKILL.md`)
   Convierte `funcionalidades.md` en especificaciones técnicas completas (`specs/`).
2. **`backend-builder`** & **`frontend-builder`** (`.agents/skills/fullstack-builder/SKILL.md`)
   Construyen la aplicación completa, contenerizada y fiel al 100% de las specs (`app/`).
3. **`qa-engineer`** (`.agents/skills/qa-engineer/SKILL.md`)
   Ejecuta pruebas automatizadas reales (unitarias, integración, reglas de negocio y smoke test en Docker) y coordina el bucle de corrección hasta pasar al 100% (`qa/`).
4. **`aws-deployer`** (`.agents/skills/aws-deployer/SKILL.md`)
   Aprovisiona y despliega en AWS EC2 con Terraform + Docker + HTTPS, valida `/health` y entrega la URL real (`infra/` y `deploy/`).

## Reglas Inquebrantables del Pipeline

- **Cero alucinaciones de éxito:** Nunca reportar QA aprobado o despliegue exitoso sin salida real de comandos ejecutados y verificación HTTP `200 OK` en `/health`.
- **Trazabilidad total:** Todo RF, RNF y regla de negocio en `funcionalidades.md` debe mapearse explícitamente en `specs/`, implementarse en `app/` y verificarse en `qa/`.
- **Compuertas de calidad (Quality Gates):**
  - Gate 1: `specs/` completo y sin huecos antes de escribir código.
  - Gate 2: `docker build` + suite QA al 100% en verde antes de tocar AWS (máximo 5 iteraciones de auto-reparación por fallo).
  - Gate 3: Healthcheck remoto `GET <URL>/health` retornando `200 OK` antes de entregar la URL final.
- **Seguridad:** Prohibido hardcodear credenciales AWS, secretos JWT o contraseñas en texto plano en el repositorio. Siempre usar `.env.example`, variables de entorno y `.gitignore`.
- **Evidencia auditable:** Cada etapa deja su entregable documentado en `specs/`, `qa/QA_REPORT.md` y `deploy/DEPLOY_RESULT.md`.
