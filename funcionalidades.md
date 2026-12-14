Supuesto: **TicketWave** es una plataforma web cloud-native para la creación de eventos presenciales, venta de entradas por zonas con aforo controlado, emisión de tickets PDF con código QR único y control de acceso en puerta en tiempo real.

### MÓDULO 1: Autenticación, usuarios y auditoría (Identidad)

* **RF-01** Registro público de compradores (nombre completo, DNI, celular, correo y contraseña) e inicio de sesión con correo y contraseña.
* **RF-02** Cierre de sesión con revocación real y expiración automática de sesión por inactividad (30 min).
* **RF-03** Recuperación de contraseña con token temporal de un solo uso.
* **RF-04** Roles con permisos diferenciados:
  * **Administrador:** control total de la plataforma, usuarios, eventos, pagos, reembolsos y auditoría.
  * **Organizador:** crea y gestiona sus eventos, zonas, aforos y reportes de ventas.
  * **Validador de puerta:** solo escanea/valida tickets QR y consulta el aforo ingresado en tiempo real.
  * **Comprador:** navega eventos públicos, compra entradas, descarga sus tickets PDF con QR y consulta su historial de órdenes.
* **RF-05** El administrador crea, edita, activa/desactiva usuarios (organizadores y validadores) y desbloquea cuentas.
* **RF-06** Bloqueo temporal de cuenta (15 min) tras 5 intentos fallidos consecutivos de login.
* **RF-07** Validar formato y unicidad de DNI (8 dígitos), celular (9 dígitos) y correo electrónico.
* **RF-08** Registro de auditoría transversal: quién creó/editó/canceló un evento, aprobó un pago, ejecutó un reembolso o validó un ticket, y cuándo.

### MÓDULO 2: Catálogo de eventos y zonas

* **RF-09** Crear evento: título, descripción, categoría (concierto, conferencia, teatro, deporte, feria), fecha y hora de inicio/fin, recinto, dirección, ciudad, imagen de portada y organizador responsable.
* **RF-10** Configurar múltiples zonas/localidades por evento (ej. VIP, Preferencial, General) con nombre, precio (S/), aforo total y límite máximo de entradas por compra.
* **RF-11** Estados del evento: `borrador`, `publicado`, `agotado` (automático cuando todas las zonas llegan a 0 disponibles), `finalizado` y `cancelado`.
* **RF-12** Editar precio de una zona sin afectar órdenes ni tickets ya emitidos.
* **RF-13** No permitir eliminar eventos que ya tengan entradas vendidas (solo cancelar o cerrar ventas, conservando el historial).
* **RF-14** Catálogo público de eventos (accesible sin login) con búsqueda por nombre/ciudad, filtro por categoría/fecha, vista de detalle con disponibilidad por zona en tiempo real y botón para compartir por enlace (link).

### MÓDULO 3: Órdenes, control de aforo y tickets QR

* **RF-15** Crear una orden de compra seleccionando evento, zona y cantidad de entradas (respetando el límite por compra y el aforo disponible).
* **RF-16** Reserva atómica de cupos: al crear una orden en estado `pendiente_pago`, los cupos quedan retenidos por 15 minutos para evitar sobreventa bajo concurrencia.
* **RF-17** Liberación automática de cupos cuando una orden expira sin pagarse (`expirada`) o es cancelada (`cancelada`).
* **RF-18** Emisión automática de tickets individuales al confirmarse el pago completo de la orden, generando un código único verificable (código alfanumérico + QR) por cada entrada.
* **RF-19** Descarga de entrada en PDF por ticket (con datos del evento, zona, asistente, código único y código QR escaneable).
* **RF-20** Portal "Mis Entradas" para el comprador con estado de sus órdenes y descarga directa de sus tickets PDF/QR.
* **RF-21** Validación / Check-in en puerta (módulo móvil para `validador` y `admin`): ingresar o escanear código QR del ticket, mostrando respuesta inmediata verde (`VÁLIDO — Ingreso registrado`) o roja (`RECHAZADO — Ya usado / Reembolsado / Inválido / Otro evento`).
* **RF-22** Panel de asistencia en vivo por evento: entradas vendidas vs. ingresadas, porcentaje de ocupación por zona y registro de hora exacta + validador que realizó el check-in.

### MÓDULO 4: Pagos, reembolsos, dashboard y reportes

* **RF-23** Registrar/confirmar pago de una orden: método (`yape`, `plin`, `tarjeta`, `transferencia`), número de operación y monto exacto; al confirmarse activa la emisión de tickets.
* **RF-24** Adjuntar comprobante de pago (imagen PNG/JPEG/WEBP) para pagos manuales (Yape/Plin/transferencia).
* **RF-25** Generar comprobante/boleta de compra en PDF por cada orden pagada.
* **RF-26** Reembolsar/anular un pago con motivo obligatorio y registro de auditoría: cambia la orden a `reembolsada`, invalida sus tickets QR y devuelve automáticamente los cupos al aforo de la zona (si el evento aún no ha finalizado).
* **RF-27** Aplicar códigos promocionales / cupones de descuento (porcentaje o monto fijo, fecha de vigencia y límite de usos).
* **RF-28** Dashboard ejecutivo con KPIs: ingresos netos totales y del mes, entradas vendidas, tasa de ocupación promedio, eventos activos y total de reembolsos.
* **RF-29** Gráfico de ingresos y entradas vendidas de los últimos 6 meses y comparativa por evento/método de pago.
* **RF-30** Reportes filtrables por evento, rango de fechas y método de pago (ventas, asistentes/check-in y reembolsos) con exportación a **Excel (`.xlsx`)** y **PDF**.
* **RF-31** Datos de la plataforma/productora configurables (nombre comercial, RUC opcional, logo, teléfono y dirección usados en los PDFs).

### Requisitos no funcionales y de plataforma Cloud-Native

* **Arquitectura de microservicios:** Descomposición en 4 microservicios independientes (`auth-service`, `events-service`, `tickets-service`, `payments-analytics-service`) + Frontend SPA, con *Database-per-Service* y contratos OpenAPI 3.1 verificables.
* **Responsive mobile-first:** Experiencia fluida en celular, especialmente en el catálogo público, "Mis Entradas" (mostrar QR) y la pantalla de validación en puerta.
* **Rendimiento:** Las pantallas principales y validación de QR responden en menos de 2 segundos.
* **Seguridad:** Contraseñas con hash (`bcrypt`), JWT con expiración por inactividad, RBAC en servidor, validación estricta de entradas, protección contra SQLi, cero secretos en el repositorio y tráfico HTTPS/TLS en el Ingress cuando aplique.
* **Observabilidad y disponibilidad (Kubernetes):** Cada microservicio expone `/healthz` (liveness) y `/readyz` (readiness verificando su BD) y logs estructurados JSON.
* **Idioma y formato:** Español, moneda en soles (`S/`), fechas en formato `dd/mm/yyyy`, zona horaria `America/Lima`.

### Reglas de negocio clave (prioritarias para el Harness QA y pruebas entre microservicios)

1. **Cero sobreventa (atomicidad de aforo):** Nunca se puede reservar ni vender más entradas que el aforo disponible de una zona; cuando todas las zonas de un evento llegan a 0, el evento pasa automáticamente a `agotado`.
2. **QR de un solo uso (anti-reingreso):** Un ticket en estado `emitido` pasa a `usado` en su primer check-in; un segundo intento con el mismo código debe rechazarse indicando la fecha/hora del primer ingreso.
3. **Rechazo de tickets inválidos en puerta:** Un ticket `reembolsado` o `cancelado` nunca puede ser validado en puerta.
4. **Expiración y liberación de reservas:** Una orden `pendiente_pago` expirada (tras 15 min) o cancelada libera de inmediato sus cupos en `events-service`.
5. **Integridad financiera en reembolsos:** Un pago reembolsado exige motivo obligatorio, invalida los tickets asociados, libera el aforo en la zona correspondiente y **no** se suma en los ingresos netos del dashboard ni reportes.
6. **Inmutabilidad de órdenes y protección de historial:** Editar el precio de una zona o aplicar un cupón no modifica órdenes ya pagadas, y un evento con entradas vendidas no puede eliminarse.
7. **Seguridad y aislamiento RBAC:** Un `validador` no puede crear eventos ni reembolsar pagos; un `comprador` solo accede a sus propias órdenes y tickets; 5 logins fallidos bloquean la cuenta (`423`).
