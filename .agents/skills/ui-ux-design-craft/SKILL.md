---
name: ui-ux-design-craft
description: >-
  Bespoke UI/UX design system and quality playbook enforcing anti-generic visual
  craft, Gestalt laws, Jakob Nielsen's 10 usability heuristics, Fitts/Hick UX
  laws, accessibility, and SOLID/Clean Code React architecture for TicketWave.
---

# UI/UX Design Craft Skill (Anti-Generic, Gestalt & Nielsen)

Guía obligatoria de diseño visual, usabilidad y mantenibilidad para construir interfaces profesionales con identidad propia (jamás plantillas genéricas por defecto).

## 1. Identidad Visual Anti-Genérica (TicketWave)
- **Personalidad de marca:** Plataforma moderna de espectáculos y eventos en vivo — estética editorial limpia con contraste nítido:
  - Superficie base cálida (`#F8F7F4` / `stone-50`), tarjetas blancas con bordes sutiles (`stone-200/80`) y sombras suaves por elevación.
  - Cabecera/acento principal profundo ("Stage Obsidian" `#0F172A` / `#18181B`) combinado con acento vibrante de marca ("Electric Coral / Ticket Amber" `#EA580C` / `#F97316` con hover `#C2410C`), jamás el clásico azul genérico por defecto.
  - Tipografía con carácter: **`Space Grotesk`** para titulares y cifras KPI, **`Plus Jakarta Sans`** para cuerpo legible y **`JetBrains Mono`** para códigos de orden, códigos QR y montos `S/` tabulares (`tabular-nums`).
  - Detalles distintivos de dominio: tarjetas estilo **ticket perforado** (muescas laterales / línea punteada en "Mis Entradas" y checkout), barras de ocupación animadas por zona y feedback de escáner de puerta a pantalla/tarjeta completa con semántica inconfundible (esmeralda `#059669` = VÁLIDO, carmesí `#DC2626` = RECHAZADO).

## 2. Leyes de Gestalt Aplicadas
- **Proximidad:** Agrupar etiquetas, valores y acciones relacionadas usando una escala estricta de espaciado (`4px/8px`: `gap-2`, `gap-4`, `p-6`); separar bloques distintos con aire generoso.
- **Similitud:** Usar un sistema único de badges semánticos por estado (`publicado`, `agotado`, `emitido`, `usado`, `reembolsado`, `pendiente_pago`) consistente en todas las vistas.
- **Figura-Fondo:** Alto contraste WCAG AA en texto y acciones críticas; en Check-in en puerta, el resultado de validación domina completamente el plano visual.
- **Continuidad y Cierre:** Flujo de checkout guiado paso a paso (1. Selección → 2. Pago con contador 15 min → 3. Entradas QR) y estructura visual clara en cada tarjeta.

## 3. Heurísticas de Usabilidad de Jakob Nielsen + Leyes de UX
1. **Visibilidad del estado del sistema:** Contador regresivo real de 15 min en órdenes pendientes, skeletons de carga en lugar de pantallas en blanco, barra de ocupación en tiempo real, toasts claros tras cada acción.
2. **Correspondencia con el mundo real:** Español natural peruano (`S/ 0.00`, `dd/mm/yyyy`, `America/Lima`, "Entradas disponibles", "Aforo completo").
3. **Control y libertad del usuario:** Botón claro para cancelar orden pendiente, limpiar filtros y regresar sin perder contexto.
4. **Consistencia y estándares (Ley de Jakob):** Patrones familiares de e-ticketing, navegación inferior fija en móvil + sidebar limpio en escritorio.
5. **Prevención de errores:** Validación inmediata de DNI (8 dígitos), celular (9 dígitos), stock máximo por compra y modal de confirmación con motivo obligatorio antes de reembolsar o cancelar.
6. **Reconocimiento antes que recuerdo:** Resumen siempre visible del evento, zona, cantidad, cupón y total durante el checkout.
7. **Eficiencia (Ley de Fitts y Ley de Hick):** Botones primarios móviles ≥ 48px de alto (`min-h-[48px]`) para compra y check-in con una mano; máximo 3–4 acciones primarias por vista para reducir carga cognitiva.
8. **Recuperación de errores:** Mensajes humanos, accionables y específicos provenientes del backend (incluyendo fecha/hora de primer ingreso en QR duplicado y bloqueo temporal `423`).

## 4. Clean Code y SOLID en Frontend
- **Single Responsibility:** Separar clientes HTTP por microservicio (`src/api/authApi.js`, `eventsApi.js`, `ticketsApi.js`, `paymentsApi.js`), utilidades de formato (`src/utils/format.js`), hooks (`src/hooks/`) y componentes presentacionales reutilizables (`src/components/`).
- **Open/Closed & Composición:** Componentes base composables (`Card`, `StatusBadge`, `TicketStubCard`, `CapacityBar`, `Modal`, `EmptyState`, `SkeletonCard`) en vez de duplicar JSX en cada página.
- **Mantenibilidad:** Ningún componente monolítico inflado; nombres semánticos claros, cero lógica de negocio duplicada en JSX y estados de carga/vacío/error manejados en todas las vistas.
