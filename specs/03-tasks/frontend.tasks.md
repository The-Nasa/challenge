# Tareas — `frontend` (`services/frontend/`)

**Contrato:** `specs/01-services/frontend/{UI_SPEC.md, API_INTEGRATION.md}`  
**Stack:** React 18 + Vite + Tailwind CSS + Nginx

- [x] Configurar proyecto Vite + React 18 + Tailwind CSS + React Router en `services/frontend/` junto con `Dockerfile` multi-stage y `nginx.conf` (fallback SPA + `/healthz`)
- [x] Implementar cliente HTTP centralizado (`src/api/client.js`), `AuthContext`, utilidades de formato Perú (`S/`, `dd/mm/yyyy`, `America/Lima`) y componentes compartidos (`Layout`, `StatusBadge`, `Toast`, `Modal`)
- [x] Implementar Catálogo Público (`/`) y Detalle de Evento (`/eventos/:id`) sin login con búsqueda, filtros, aforo en tiempo real y botón **"Copiar enlace"** (`RF-14`, sin WhatsApp)
- [x] Implementar pantallas de autenticación (`/login` con manejo `423`, `/registro`, `/recuperar-clave`, `/restablecer-clave`) y cierre de sesión (`RF-01`..`RF-07`)
- [x] Implementar Checkout (`/checkout/:orderId`) con temporizador regresivo de 15 min, validación de cupón, pago (`yape`, `plin`, `tarjeta`, `transferencia`), carga de voucher y cancelación (`RF-15`..`RF-17`, `RF-23`, `RF-24`, `RF-27`)
- [x] Implementar portal mobile-first **"Mis Entradas"** (`/mis-entradas`) con estado de órdenes, descarga de boleta PDF, visor QR grande y descarga de Ticket PDF (`RF-18`..`RF-20`, `RF-25`)
- [x] Implementar módulo móvil **Validador en Puerta** (`/validador`) con feedback instantáneo VERDE/ROJO y panel de **Asistencia en Vivo** por zona (`RF-21`, `RF-22`)
- [x] Implementar gestión de eventos y zonas (`/gestion/eventos`, `/gestion/eventos/:id`), gestión de pagos y reembolsos (`/gestion/pagos`) y cupones (`/gestion/cupones`) (`RF-09`..`RF-13`, `RF-26`, `RF-27`)
- [x] Implementar Dashboard Ejecutivo con KPIs y gráfico de 6 meses (`/dashboard`), Reportes con exportación Excel/PDF (`/reportes`) y vistas Admin (`/admin/usuarios`, `/admin/auditoria`, `/admin/configuracion`) (`RF-05`, `RF-08`, `RF-28`..`RF-31`)
- [x] Verificar `npm run build` exitoso (cero errores — verificado: `vite build` exit 0, 2214 módulos) y probar navegación responsive mobile-first contra el Gateway Nginx local (verificado en Phase 3 QA Gate 2: `GET /` `200 OK` en `13.63 ms`, `<div id="root">`, 0 referencias WhatsApp)
