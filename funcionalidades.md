
Supuesto: es un negocio de comidas por suscripción ("pensión" = cliente que paga por semana o mes y recibe sus almuerzos).

### MÓDULO 1: Autenticación y usuarios

* **RF-01** Login con correo y contraseña.
* **RF-02** Cierre de sesión y expiración automática de sesión por inactividad (30 min).
* **RF-03** Recuperación de contraseña por correo.
* **RF-04** Roles: Administrador (todo) y Operador (solo entregas y consulta de clientes).
* **RF-05** El administrador crea, edita y desactiva usuarios operadores.
* **RF-06** Bloqueo temporal tras 5 intentos fallidos de login.

### MÓDULO 2: Clientes

* **RF-07** Registrar cliente: nombres, DNI, celular, dirección de entrega, referencia, correo (opcional), observaciones (alergias, "sin ají", etc.).
* **RF-08** Editar y desactivar cliente (no se borra, para conservar el historial).
* **RF-09** Listado con búsqueda por nombre, DNI o celular, y filtros por estado (activo, suspendido, moroso).
* **RF-10** Ficha del cliente con plan actual, historial de pagos, historial de entregas y deuda pendiente.
* **RF-11** Validar que el DNI (8 dígitos) y el celular (9 dígitos) tengan formato correcto y no se repitan.

### MÓDULO 3: Planes de pensión

* **RF-12** Crear planes con nombre, precio, duración (semanal, quincenal, mensual) y comidas incluidas (solo almuerzo, desayuno y almuerzo, etc.).
* **RF-13** Definir días de servicio del plan (lunes a viernes, lunes a sábado).
* **RF-14** Editar precio de un plan sin afectar suscripciones ya activas.
* **RF-15** Activar o desactivar planes.

### MÓDULO 4: Suscripciones

* **RF-16** Asignar un plan a un cliente con fecha de inicio. La fecha de vencimiento se calcula sola.
* **RF-17** Estados de suscripción: pendiente de pago, activa, por vencer (3 días antes), vencida, suspendida, cancelada.
* **RF-18** Suspender una suscripción temporalmente (viaje, enfermedad) con fecha de inicio y fin; los días suspendidos se reponen al final.
* **RF-19** Renovar una suscripción con un clic, manteniendo el mismo plan.
* **RF-20** Cambiar de plan a mitad del periodo, calculando la diferencia a pagar o a favor.
* **RF-21** Un cliente no puede tener dos suscripciones activas al mismo tiempo.

### MÓDULO 5: Pagos

* **RF-22** Registrar un pago: cliente, monto, fecha, método (efectivo, Yape, Plin, transferencia) y número de operación.
* **RF-23** Pagos parciales: el sistema calcula el saldo pendiente.
* **RF-24** Adjuntar foto del comprobante (captura de Yape o voucher).
* **RF-25** El pago completo activa la suscripción automáticamente.
* **RF-26** Anular un pago, con motivo obligatorio y registro de quién lo hizo.
* **RF-27** Generar recibo simple en PDF por cada pago.
* **RF-28** Lista de morosos: clientes con suscripción vencida o saldo pendiente, ordenados por días de atraso.
* **RF-29** Pagos adelantados o saldo a favor aplicado a la siguiente renovación.

### MÓDULO 6: Menú del día

* **RF-30** Registrar el menú diario: entrada, plato de fondo, bebida, postre.
* **RF-31** Planificar el menú de la semana con anticipación.
* **RF-32** Copiar el menú de una semana anterior como base.
* **RF-33** Vista pública simple del menú del día, con enlace para compartir por WhatsApp.

### MÓDULO 7: Entregas

* **RF-34** Lista automática de entregas del día: solo clientes con suscripción activa y que no estén suspendidos.
* **RF-35** Marcar cada entrega como entregada, no entregada (con motivo) o reprogramada.
* **RF-36** Ordenar las entregas por zona o ruta.
* **RF-37** Registrar hora de entrega.
* **RF-38** Los días de servicio no entregados se reponen o descuentan según la regla definida.
* **RF-39** Historial de entregas por cliente y por fecha.

### MÓDULO 8: Notificaciones

* **RF-40** Aviso al administrador de suscripciones por vencer (3 días antes) y vencidas.
* **RF-41** Mensaje de cobranza prearmado para WhatsApp (enlace `wa.me` con texto listo para enviar).
* **RF-42** Recordatorio de renovación al cliente con el mismo mecanismo.

### MÓDULO 9: Dashboard y reportes

* **RF-43** Dashboard con: ingresos del mes, clientes activos, suscripciones por vencer, total de morosos y entregas de hoy.
* **RF-44** Gráfico de ingresos de los últimos 6 meses.
* **RF-45** Reporte de pagos por rango de fechas y método de pago.
* **RF-46** Reporte de deudas pendientes por cliente.
* **RF-47** Reporte de entregas por periodo.
* **RF-48** Exportar reportes a Excel (.xlsx) y PDF.

### MÓDULO 10: Configuración y auditoría

* **RF-49** Datos del negocio: nombre, RUC (opcional), logo, teléfono, dirección (se usan en los recibos).
* **RF-50** Registro de auditoría: quién creó, editó o anuló cada pago o suscripción, y cuándo.
* **RF-51** Copia de seguridad automática diaria de la base de datos.

### Requisitos no funcionales

* **Responsive:** debe usarse bien desde el celular, porque se usará en la ruta de entregas.
* **Rendimiento:** las pantallas principales cargan en menos de 3 segundos.
* **Seguridad:** contraseñas con hash (bcrypt), HTTPS, validación de datos en servidor y protección contra inyección SQL.
* **Disponibilidad:** ruta `/health` para la prueba de humo del despliegue.
* **Idioma y formato:** español, moneda en soles (S/), fechas en formato día/mes/año, zona horaria America/Lima.

### Reglas de negocio clave (las que más deben probar tus QA)

1. Una suscripción vence automáticamente al llegar a su fecha final.
2. Un cliente suspendido o moroso no aparece en la lista de entregas.
3. El saldo pendiente = precio del plan − suma de pagos no anulados.
4. Un pago anulado no cuenta en ingresos ni en saldos.
5. No se puede registrar un pago mayor a la deuda sin generar saldo a favor.
6. Los días suspendidos extienden la fecha de vencimiento.
