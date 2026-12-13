# Spec-to-URL Autonomous Software Factory — Sistema de Pensión de Comidas

Fábrica autónoma multi-agente que toma únicamente [`funcionalidades.md`](funcionalidades.md) y ejecuta de punta a punta **Especificación → Construcción → QA con Docker → Despliegue en AWS EC2 con HTTPS**, entregando una URL pública verificada.

## URL Pública Verificada (Producción en AWS EC2)

- **Aplicación Web (HTTPS):** https://3-129-62-85.sslip.io
- **Menú Público del Día (sin login):** https://3-129-62-85.sslip.io/menu-hoy
- **Healthcheck (`/health`):** https://3-129-62-85.sslip.io/health

> Evidencia completa de verificación remota (TLS Let's Encrypt válido, tiempos de respuesta y recursos AWS): [`deploy/DEPLOY_RESULT.md`](deploy/DEPLOY_RESULT.md).

---

## Arquitectura Multi-Agente (Pipeline Spec-to-URL)

```text
funcionalidades.md
   │
   ▼
[1. spec-architect]  ──► specs/ (ARCHITECTURE, DATA_MODEL, API_CONTRACT, TEST_PLAN)  [Gate 1: 100% RF/RNF]
   │
   ▼
[2. backend-builder + frontend-builder] ──► app/ (FastAPI + SQLite + React/Vite/Tailwind + Dockerfile)
   │
   ▼
[3. qa-engineer]     ──► qa/QA_REPORT.md (25/25 Pytest + Docker Build + Live E2E)    [Gate 2: 100% PASS]
   │
   ▼
[4. aws-deployer]    ──► infra/ + deploy/DEPLOY_RESULT.md (Terraform + EC2 + Caddy)  [Gate 3: 200 OK HTTPS]
```

Las reglas y playbooks reutilizables del equipo viven en [`AGENTS.md`](AGENTS.md) y [`.agents/skills/`](.agents/skills/).

---

## Alcance Implementado y Verificado

- **51 Requerimientos Funcionales (`RF-01` – `RF-51`)** en 10 módulos: Autenticación y RBAC, Clientes, Planes de Pensión, Suscripciones, Pagos y Morosos, Menú del Día + Vista Pública, Entregas Móviles por Ruta, Notificaciones WhatsApp (`wa.me`), Dashboard + Reportes Excel/PDF, Configuración + Auditoría + Backups diarios.
- **5 Requisitos No Funcionales:** Responsive mobile-first, carga `< 3s`, seguridad (`bcrypt`, HTTPS, bloqueo 5 intentos, inactividad 30 min, SQLi-safe), `/health` y formato Perú (español, `S/`, `dd/mm/yyyy`, `America/Lima`).
- **6 Reglas de Negocio Clave** validadas automáticamente en [`qa/QA_REPORT.md`](qa/QA_REPORT.md): vencimiento automático, exclusión de suspendidos/morosos en entregas, saldo exacto con `Decimal`, anulación auditada excluida de saldos/ingresos, sobrepago → saldo a favor en renovaciones, y reposición de días suspendidos.

---

## Estructura del Repositorio

```text
.
├── AGENTS.md                 # Reglas del orquestador y compuertas de calidad
├── .agents/skills/           # Playbooks de spec-architect, fullstack-builder, qa-engineer, aws-deployer y spec-to-url
├── funcionalidades.md        # Entrada única de requerimientos funcionales
├── specs/                    # Entregables Fase 1 (ARCHITECTURE, DATA_MODEL, API_CONTRACT, TEST_PLAN)
├── app/                      # Entregables Fase 2 (backend/, frontend/, Dockerfile, docker-compose.yml)
├── qa/                       # Entregables Fase 3 (QA_REPORT.md, docker_smoke_test.py)
├── infra/                    # Entregables Fase 4 (terraform/, deploy/, destroy.ps1)
└── deploy/                   # Evidencia verificada de despliegue (DEPLOY_RESULT.md)
```

---

## Ejecución Local Rápida (Docker)

```bash
cd app
cp .env.example .env
docker compose up --build
# Disponible en http://localhost:8000 (y /health)
```

## Limpieza de Infraestructura en AWS

Para destruir la instancia EC2, Security Group y Key Pair y evitar cobros en AWS:

```powershell
.\infra\destroy.ps1
```
