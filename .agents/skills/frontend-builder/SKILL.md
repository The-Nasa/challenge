---
name: frontend-builder
description: >-
  Builds the responsive mobile-first Spanish SPA inside services/frontend/
  (React 18 + Vite + Tailwind + Nginx) strictly matching
  specs/01-services/frontend/ and unified Gateway API routes, updating
  specs/03-tasks/frontend.tasks.md.
---

# Frontend Builder Agent (v2 — Microservices Gateway SPA)

Implementa la SPA responsive mobile-first en español dentro de `services/frontend/` siguiendo:
- `.agents/skills/ui-ux-design-craft/SKILL.md` (**obligatorio**: estética anti-genérica TicketWave, leyes de Gestalt, 10 heurísticas de Jakob Nielsen, leyes de Fitts/Hick y Clean Code/SOLID en React)
- `specs/01-services/frontend/UI_SPEC.md`
- `specs/01-services/frontend/API_INTEGRATION.md`
- `specs/03-tasks/frontend.tasks.md`

## Estándares Obligatorios

1. **Rutas unificadas vía Gateway/Ingress:** todas las llamadas API usan rutas relativas (`/api/auth/...`, `/api/events/...`, `/api/tickets/...`, `/api/payments/...`) sin hardcodear dominios ni IPs, de modo que funciona idéntico en `docker-compose` local y en Kubernetes EKS Ingress.
2. **Mobile-first real:** experiencia impecable en celular para catálogo público, compra de entradas, "Mis Entradas" (visualización de QR y descarga PDF) y pantalla de **Validación / Check-in en puerta** con feedback visual inmediato verde/rojo.
3. **RBAC en interfaz:** adaptar navegación y acciones según el rol (`admin`, `organizador`, `validador`, `comprador`) sin exponer opciones indebidas.
4. **Formato Perú:** 100% español, moneda `S/ 0.00`, fechas `dd/mm/yyyy`, zona horaria `America/Lima`.
5. **Contenerización:** `services/frontend/Dockerfile` multi-stage (`node:20-alpine` → `nginx:1.27-alpine`) con `nginx.conf` preparado para SPA fallback (`try_files $uri /index.html`) y endpoint `/healthz` retornando `200 OK`.
6. **Verificación y Task Harness:** ejecutar `npm install && npm run build` con código `0` y marcar `[x]` solo las tareas verificadas en `specs/03-tasks/frontend.tasks.md`.
