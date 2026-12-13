---
name: spec-architect
description: >-
  Transforms a functional requirements markdown file (e.g. funcionalidades.md)
  into complete, unambiguous technical specifications, data model, API contract,
  UI map, and QA test plan inside specs/. Use at Phase 1 of the Spec-to-URL pipeline.
---

# Spec Architect Agent

Convierte requerimientos funcionales en lenguaje de negocio en especificaciones técnicas listas para que los agentes desarrolladores y QA trabajen en paralelo sin ambigüedades.

## Entrada esperada
- Archivo fuente de requerimientos (por defecto `funcionalidades.md` en la raíz del proyecto).

## Entregables obligatorios en `specs/`

1. **`specs/ARCHITECTURE.md`**
   - Stack técnico elegido (por defecto: Backend FastAPI + SQLAlchemy + SQLite/PostgreSQL, Frontend React + Vite + Tailwind servido en un único contenedor Docker, Caddy para HTTPS en EC2).
   - Estructura exacta de carpetas del proyecto (`app/backend`, `app/frontend`, `infra/`).
   - Estrategia de seguridad (bcrypt, JWT con expiración por inactividad, RBAC, rate-limit/bloqueo por intentos fallidos, sanitización contra SQLi).
   - Estrategia de backups automáticos diarios, zona horaria (`America/Lima`), moneda (`S/`), idioma (español) y `/health`.

2. **`specs/DATA_MODEL.md`**
   - Entidades, tablas, columnas, tipos, claves foráneas, índices y constraints únicos (ej. DNI 8 dígitos, celular 9 dígitos).
   - Máquinas de estado explícitas (ej. estados de suscripción y transiciones válidas).
   - Tabla de auditoría y reglas exactas de cálculo (saldos, saldos a favor, prorrateos, reposición de días suspendidos).

3. **`specs/API_CONTRACT.md`**
   - Todos los endpoints REST agrupados por módulo, con método, ruta, roles permitidos, request/response JSON, códigos de error y validaciones.
   - Endpoints especiales: `/health`, vista pública del menú, subida de comprobantes, descarga de PDF y exportación `.xlsx`/PDF.
   - Matriz de trazabilidad **RF-XX → Endpoint(s) → Pantalla(s)**.

4. **`specs/TEST_PLAN.md`**
   - Casos de prueba concretos para **todos** los RF, RNF y especialmente cada **regla de negocio clave**.
   - Criterios exactos de aceptación para que `qa-engineer` automatice pruebas unitarias, de integración API y E2E/smoke en Docker.

## Validación antes de terminar (Gate 1)
- Verificar con una tabla de cobertura que el 100% de los RF, RNF y reglas de negocio de `funcionalidades.md` aparecen cubiertos sin contradicciones.
