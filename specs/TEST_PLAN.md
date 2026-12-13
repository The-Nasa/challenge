# Plan de Pruebas Automatizadas (QA Test Plan)

Este plan define los criterios de aceptación obligatorios para que `qa-engineer` implemente y ejecute la suite automatizada en `qa/tests/` y valide **Gate 2** (100% de pruebas en verde + `docker build` + smoke test en contenedor Docker real) antes de habilitar el despliegue en AWS EC2.

---

## 1. Niveles de Prueba y Herramientas

1. **Pruebas Unitarias (`qa/tests/test_unit_rules.py`):**
   - Lógica de fechas en `America/Lima`, cálculo de `end_date` por duración (`semanal`, `quincenal`, `mensual`) y días de servicio (`lunes_a_viernes`, `lunes_a_sabado`), conteo/extensión de días suspendidos, precisión `Decimal(10,2)`, construcción de enlaces `wa.me`.
2. **Pruebas de Integración API y Reglas de Negocio (`qa/tests/test_api_*.py`):**
   - `pytest` + `fastapi.testclient.TestClient` sobre base de datos SQLite temporal aislada por test (con `PRAGMA foreign_keys=ON` y `WAL`).
   - Cobertura completa de los 10 módulos (`RF-01` a `RF-51`) y las 6 Reglas de Negocio Clave.
3. **Pruebas de Seguridad (`qa/tests/test_security.py`):**
   - RBAC (`admin` vs `operador`), bloqueo por 5 intentos fallidos (`423`), revocación de sesión en logout, expiración por inactividad de 30 min, intento de inyección SQL en búsquedas, subida de archivos no-imagen en comprobantes/logo, prevención de path traversal en descarga de backups, verificación de hash `bcrypt` en DB.
4. **Pruebas Smoke / E2E en Contenedor Docker (`qa/tests/test_docker_smoke.py` o script ejecutado contra `http://localhost:8000`):**
   - Build real con `docker build` del `app/Dockerfile` multi-etapa.
   - Arranque del contenedor, verificación de `GET /health` -> `200 OK`, carga del frontend SPA (`GET /` -> `200 OK` HTML), vista pública `/menu-hoy` y `/api/v1/public/menu/today`, login real, flujo completo Cliente -> Plan -> Suscripción -> Pago -> Recibo PDF -> Entrega -> Exportación Excel/PDF -> Backup, y verificación de tiempos de respuesta `< 3s`.

---

## 2. Casos de Prueba por Módulo (RF-01 a RF-51)

### Módulo 1: Autenticación y Usuarios (`RF-01`..`RF-06`)
| Caso | RF | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-AUTH-01 | RF-01 | Login con credenciales válidas del admin inicial | `200 OK`, retorna `access_token`, `user.role == "admin"`, crea fila en `user_sessions` |
| TC-AUTH-02 | RF-01 | Login con contraseña incorrecta | `401 Unauthorized`, incrementa `failed_login_attempts` |
| TC-AUTH-03 | RF-02 | Logout con token válido y reintento posterior con mismo token | `POST /auth/logout` -> `200 OK`; siguiente `GET /auth/me` con mismo token -> `401 Unauthorized` |
| TC-AUTH-04 | RF-02 | Expiración por inactividad > 30 min (simular `expires_at` vencido en `user_sessions`) | `GET /auth/me` -> `401 Unauthorized` (`SESSION_EXPIRED`); actividad dentro de 30 min extiende `expires_at` |
| TC-AUTH-05 | RF-03 | Recuperación de contraseña completa sin SMTP (`forgot-password` -> `reset-password` -> `login`) | `forgot-password` retorna `200` con `demo_reset_token`; token almacenado como SHA-256; `reset-password` actualiza `password_hash` y marca `used_at`; reuso del token falla con `400`; login con nueva contraseña retorna `200` |
| TC-AUTH-06 | RF-04 | Matriz RBAC: usuario `operador` accede a entregas y consulta clientes, pero intenta crear cliente/plan/pago/usuario/reporte/backup | Permitidos -> `200`; restringidos -> `403 Forbidden` |
| TC-AUTH-07 | RF-05 | Admin crea, edita y desactiva un operador | `POST /users` -> `201`; `PUT /users/{id}` -> `200`; `PATCH /users/{id}/status` (`is_active=false`) revoca sesión y bloquea login futuro (`401`) |
| TC-AUTH-08 | RF-06 | 5 intentos fallidos consecutivos de login | Intentos 1..4 -> `401`; intento 5 -> `423 Locked` (`ACCOUNT_LOCKED`); intento 6 incluso con contraseña correcta -> `423 Locked` mientras `locked_until > now` |

### Módulo 2: Clientes (`RF-07`..`RF-11`)
| Caso | RF | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-CLI-01 | RF-07 | Crear cliente con todos los campos (incl. observaciones `"Sin ají"`, correo opcional, zona) | `201 Created`, `is_active == true`, `credit_balance == 0.00` |
| TC-CLI-02 | RF-08 | Editar dirección/observaciones y desactivar cliente | `PUT` -> `200`; `PATCH /status` -> `is_active=false`; registro sigue en DB con historial intacto (`GET /clients/{id}` sigue accesible) |
| TC-CLI-03 | RF-09 | Buscar por nombre, DNI y celular; filtrar por `activo`, `suspendido`, `moroso`, `inactivo` | Retorna exactamente el subconjunto esperado para cada filtro |
| TC-CLI-04 | RF-10 | Consultar ficha de cliente (`GET /clients/{id}`) | Incluye `current_subscription`, `payments`, `deliveries`, `total_pending_debt`, `credit_balance` |
| TC-CLI-05 | RF-11 | Validar DNI != 8 dígitos (`"1234567"`, `"1234567A"`), celular != 9 dígitos (`"98765432"`), y DNI/celular duplicados | Formatos inválidos -> `422`; duplicados -> `409 Conflict` |

### Módulo 3: Planes de Pensión (`RF-12`..`RF-15`)
| Caso | RF | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-PLN-01 | RF-12, RF-13 | Crear planes `semanal`/`quincenal`/`mensual` con `lunes_a_viernes` y `lunes_a_sabado` y comidas incluidas | `201 Created`; `total_service_days` = 5/6, 10/12, 20/24 respectivamente |
| TC-PLN-02 | RF-14 | Editar precio de un plan (ej. de `S/ 200.00` a `S/ 250.00`) teniendo suscripciones activas | El plan actualiza a `250.00`, pero la suscripción ya creada conserva `agreed_price == 200.00` y su `pending_balance` no cambia |
| TC-PLN-03 | RF-15 | Desactivar plan y tratar de asignarlo a un nuevo cliente | `PATCH /plans/{id}/status` (`is_active=false`) -> `200`; `POST /subscriptions` con ese plan -> `400 Bad Request` |

### Módulo 4: Suscripciones (`RF-16`..`RF-21`, Reglas 1 y 6)
| Caso | RF / Regla | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-SUB-01 | RF-16 | Asignar plan semanal L-V iniciando lunes `2026-06-01` | `end_date == 2026-06-05`, `status == "pendiente_pago"`, `pending_balance == agreed_price` |
| TC-SUB-02 | RF-16 | Asignar plan mensual L-S iniciando lunes `2026-06-01` | 24 días de servicio -> `end_date == 2026-06-27` |
| TC-SUB-03 | RF-17, **Regla 1** | Auto-vencimiento: suscripción con `end_date < today_lima` | Al sincronizar/listar pasa automáticamente a `vencida` |
| TC-SUB-04 | RF-17, **Regla 1** | Estado `por_vencer`: suscripción activa con `end_date` a 0, 1, 2 o 3 días de `today_lima` | Pasa automáticamente a `por_vencer`; si faltan 4+ días permanece `activa` |
| TC-SUB-05 | RF-18, **Regla 6** | Suspender suscripción L-V (ej. Mié a Vie = 3 días de servicio) | `suspended_service_days == 3`; `end_date` se extiende exactamente 3 días hábiles (saltando sábado y domingo); si `today_lima` está dentro del rango, `status == "suspendida"` |
| TC-SUB-06 | RF-18, **Regla 6** | Suspensión que cruza fin de semana (Vie a Lun en plan L-V) | Cuenta solo Vie y Lun = 2 días de servicio (excluye Sáb y Dom) y extiende `end_date` en 2 días hábiles |
| TC-SUB-07 | RF-19, RF-29 | Renovar suscripción vencida con 1 clic (y verificar aplicación automática de `credit_balance`) | Crea nueva suscripción con mismo plan; si el cliente tenía `S/ 50.00` a favor y el plan cuesta `S/ 200.00`, `pending_balance == 150.00` y `credit_balance == 0.00`; si cubría el 100%, nace `activa` |
| TC-SUB-08 | RF-20 | Cambio de plan a mitad del periodo (upgrade y downgrade) | Upgrade: calcula `difference > 0`, cancela suscripción anterior, crea nueva por días restantes con `pending_balance == difference`; Downgrade: calcula `difference < 0`, acredita `abs(difference)` en `client.credit_balance` y deja nueva suscripción `activa` |
| TC-SUB-09 | RF-21 | Intentar asignar una segunda suscripción a un cliente que ya tiene una suscripción viva (`pendiente_pago`/`activa`/`por_vencer`/`suspendida`) | `409 Conflict` (`ACTIVE_SUBSCRIPTION_EXISTS`) |

### Módulo 5: Pagos (`RF-22`..`RF-29`, Reglas 3, 4 y 5)
| Caso | RF / Regla | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-PAY-01 | RF-22, RF-23, **Regla 3** | Plan de `S/ 200.00`; pago parcial 1 de `S/ 80.00` (Yape) | `pending_balance == 120.00`; suscripción permanece `pendiente_pago` |
| TC-PAY-02 | RF-25, **Regla 3** | Pago parcial 2 de `S/ 120.00` (Plin) completando el saldo | `pending_balance == 0.00`; suscripción se activa automáticamente (`activa` o `por_vencer`) |
| TC-PAY-03 | RF-24 | Subir foto comprobante PNG/JPEG válido y descargarla | `POST /payments/{id}/voucher` -> `200`; `GET /payments/{id}/voucher` retorna bytes de imagen; subir `.exe`/`.txt` falla con `400` |
| TC-PAY-04 | RF-26, **Regla 4** | Anular pago sin motivo vs con motivo obligatorio | Sin motivo -> `422`/`400`; con motivo -> `200`, `is_voided=true`, guarda `void_reason`, `voided_by`, `voided_at`, excluye de ingresos Dashboard y Reportes, restaura `pending_balance` y revierte suscripción a `pendiente_pago`, crea entrada en `audit_logs` |
| TC-PAY-05 | RF-27, RF-49 | Descargar recibo PDF de un pago | `200 OK`, `Content-Type: application/pdf`, empieza con `%PDF`, incluye datos del negocio configurados |
| TC-PAY-06 | RF-28 | Lista de morosos con 2 clientes (uno con 5 días de atraso, otro con 2 días) | Ambos aparecen ordenados descendentemente (`5` antes que `2`) con `whatsapp_collection_url` válido |
| TC-PAY-07 | RF-29, **Regla 5** | Sobrepago: deuda `S/ 100.00`, cliente paga `S/ 140.00` | `applied_amount == 100.00`, `credit_generated == 40.00`, `pending_balance == 0.00`, `client.credit_balance == 40.00`, suscripción se activa; al renovar se descuentan los `S/ 40.00` |
| TC-PAY-08 | RF-29, **Regla 5** | Pago adelantado sin suscripción pendiente (`S/ 60.00`) | `applied_amount == 0.00`, `credit_generated == 60.00`, `client.credit_balance == 60.00`, cuenta en ingresos del mes |

### Módulo 6: Menú del Día (`RF-30`..`RF-33`)
| Caso | RF | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-MNU-01 | RF-30 | Registrar menú diario con entrada, plato de fondo, bebida y postre | `PUT /menus/{date}` -> `200`; `GET /menus/today` retorna el menú guardado |
| TC-MNU-02 | RF-31 | Planificar varios días de la semana y consultar `GET /menus/week` | Retorna 7 días con los menús en sus fechas correspondientes |
| TC-MNU-03 | RF-32 | Copiar semana anterior (`POST /menus/copy-week`) | Copia todos los platos a la semana destino preservando el día de la semana |
| TC-MNU-04 | RF-33 | Consultar vista pública sin autenticación (`GET /api/v1/public/menu/today`) | `200 OK` sin token, retorna menú y `whatsapp_share_url` iniciando en `https://wa.me/` |

### Módulo 7: Entregas (`RF-34`..`RF-39`, Regla 2)
| Caso | RF / Regla | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-DEL-01 | RF-34, **Regla 2** | 5 clientes: (1) activo al día L-V, (2) suspendido hoy, (3) moroso con deuda pendiente, (4) suscripción vencida, (5) cliente inactivo | En un día laborable (L-V), `GET /deliveries/daily` incluye **únicamente** al cliente (1). Clientes (2), (3), (4) y (5) NO aparecen |
| TC-DEL-02 | RF-34, **Regla 2** | Anulación de pago de un cliente que ya tenía entrega `pendiente` hoy | Al volver a consultar `GET /deliveries/daily`, el cliente ahora moroso desaparece de la lista |
| TC-DEL-03 | RF-34, RF-13 | Día sábado: cliente L-V vs cliente L-S (ambos activos y al día) | `GET /deliveries/daily?date=<sábado>` incluye solo al cliente L-S |
| TC-DEL-04 | RF-35, RF-37 | Marcar entrega como `entregada` | `status == "entregada"` y `delivered_at` registrado (hora Lima) |
| TC-DEL-05 | RF-35, RF-38 | Marcar entrega como `no_entregada` sin motivo vs con política `reponer` | Sin motivo -> `422`/`400`; con motivo y `reponer` -> extiende `subscription.end_date` en 1 día de servicio y `policy_applied == true` (reintento no duplica reposición) |
| TC-DEL-06 | RF-35, RF-38 | Marcar entrega como `no_entregada` con política `descontar` | Suma `agreed_price / total_service_days` (redondeado a 2 decimales) a `client.credit_balance` |
| TC-DEL-07 | RF-35 | Marcar entrega como `reprogramada` | Guarda `status == "reprogramada"` y `rescheduled_to_date` |
| TC-DEL-08 | RF-36 | Ordenamiento por zona y ruta (`zone`, `route_order`) + `PATCH /deliveries/reorder` | Lista ordenada por `zone ASC, route_order ASC` |
| TC-DEL-09 | RF-39 | Consultar historial de entregas filtrando por `client_id` y rango `date_from`..`date_to` | Retorna únicamente entregas del cliente y rango solicitado |

### Módulo 8: Notificaciones (`RF-40`..`RF-42`)
| Caso | RF | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-NOT-01 | RF-40 | Consultar `GET /notifications` con suscripción `por_vencer` y otra `vencida` | Retorna conteos exactos y ambos listados |
| TC-NOT-02 | RF-41, RF-42 | Validar enlaces WhatsApp generados para cobranza y renovación | URLs contienen `https://wa.me/51<celular>?text=`, nombre del cliente, nombre del negocio y texto codificado en español |

### Módulo 9: Dashboard y Reportes (`RF-43`..`RF-48`)
| Caso | RF | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-RPT-01 | RF-43, RF-44 | Consultar `GET /dashboard` con pagos válidos, anulados, clientes activos, morosos y entregas de hoy | `monthly_income` excluye anulados e internos; `income_last_6_months` tiene exactamente 6 meses ordenados; KPIs coinciden con DB |
| TC-RPT-02 | RF-45, RF-48 | Reporte de pagos por rango y método en JSON, `.xlsx` y `.pdf` | JSON exacto; `.xlsx` legible con `openpyxl` (cabecera `PK`); `.pdf` empieza con `%PDF` |
| TC-RPT-03 | RF-46, RF-48 | Reporte de deudas pendientes en JSON, `.xlsx` y `.pdf` | Incluye todos los clientes con deuda; exportaciones válidas |
| TC-RPT-04 | RF-47, RF-48 | Reporte de entregas por periodo en JSON, `.xlsx` y `.pdf` | Conteos por estado exactos; exportaciones válidas |

### Módulo 10: Configuración, Auditoría y Backups (`RF-49`..`RF-51`)
| Caso | RF | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-CFG-01 | RF-49 | Actualizar datos del negocio (nombre, RUC 11 dígitos, teléfono, dirección) y subir logo | `PUT /business` -> `200`; `POST /business/logo` -> `200`; `GET /business/logo` -> `200` imagen; recibo PDF refleja cambios |
| TC-CFG-02 | RF-50 | Verificar `GET /audit-logs` tras crear suscripción, suspender, registrar pago y anular pago | Existen entradas auditadas con `entity_type`, `entity_id`, `action`, `user_id`, `user_email`, `created_at` y detalles JSON |
| TC-CFG-03 | RF-51 | Ejecutar backup manual (`POST /backups/run`), listar (`GET /backups`) y descargar | Crea archivo `.db` válido en `/data/backups/`, descargable por admin; path traversal (`../pension.db`) rechazado con `400`/`404` |

---

## 3. Casos de Prueba de Seguridad y Requisitos No Funcionales

| Caso | RNF | Escenario | Resultado Esperado |
|---|---|---|---|
| TC-SEC-01 | Seguridad | Verificar en DB que `users.password_hash` inicia con `$2b$` (bcrypt) y no contiene texto plano | Hash bcrypt verificado |
| TC-SEC-02 | Seguridad | Intento de SQL Injection en `/clients?search=' OR 1=1 --` y `/auth/login` | Tratado como string literal parametrizado; no filtra ni elude autenticación |
| TC-SEC-03 | Seguridad | Acceso sin token a todos los endpoints privados | `401 Unauthorized` |
| TC-NFR-01 | Disponibilidad | `GET /health` en contenedor Docker en ejecución | `200 OK`, `status == "ok"`, `database == "connected"`, `timezone == "America/Lima"` |
| TC-NFR-02 | Rendimiento | Medir tiempo de respuesta de `/health`, `/dashboard`, `/deliveries/daily`, `/clients` y `/` (SPA) | Todos responden en `< 3.0s` (objetivo `< 500ms` local) |
| TC-NFR-03 | Idioma/Formato | Verificar respuestas, recibo PDF y UI en español, moneda `S/`, fecha `dd/mm/yyyy` | 100% conforme |
| TC-NFR-04 | Responsive | Verificar meta viewport, clases responsive Tailwind (`sm:/md:/lg:`) y build sin errores de Vite | Bundle generado limpiamente y servido por FastAPI en `/` |

---

## 4. Criterio de Aprobación de Gate 2

`qa-engineer` aprobará Gate 2 **únicamente** cuando:
1. El 100% de las pruebas en `qa/tests/` pasen en verde (`0 failed`, `0 errors`).
2. `docker build` del contenedor único en `app/` termine con código `0`.
3. El contenedor Docker arranque limpiamente, responda `200 OK` en `GET /health` y supere el smoke test E2E real.
4. Toda la evidencia (comandos ejecutados + salidas reales) quede documentada en `qa/QA_REPORT.md`.
