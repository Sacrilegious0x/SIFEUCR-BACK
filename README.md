# SIFEUCR

Sistema de Información Financiera de la Federación de Estudiantes de la Universidad de Costa Rica (SIFEUCR).

SIFEUCR es una plataforma para la gestión, control y trazabilidad de solicitudes de gasto de las unidades ejecutoras de la FEUCR (asociaciones y órganos), administrada por la Secretaría de Finanzas. En fases futuras, el sistema incorporará mecanismos de transparencia pública.

---

## Alcance

### Estado actual (desarrollo)

Incluye:
- Dashboard por **unidad ejecutora activa** con montos anuales/semestre y disponibles por categoría.
- Módulo de **Servicios Externos** (solicitudes, edición, confirmación y revisión).
- Módulo de **Proveedores** con flujo de **solicitudes de alta/cambio** y bandeja de revisión.
- Módulo de **Activos** con solicitudes por unidad, bandejas de revisión (COES/Finanzas) y catálogo anual.
- Módulo de **Finanzas** para cálculo de montos disponibles y resumen de presupuesto (movimientos económicos).
- Bitácora central (**Audit Log**) para registrar acciones relevantes.

No incluye (por ahora):
- Integración con procesos externos UCR (compras/recepción).
- Portal de transparencia pública.
- Catálogo completo de suministros (hay categoría presupuestaria y cálculo, pero no un flujo funcional completo).
- Reportería avanzada/exportaciones.

---

## Módulos principales

### Core (unidades, roles, dashboard)
- Selección de **unidad ejecutora activa** (sesión) y dashboard en `/home/`.
- Presupuesto anual por unidad y cálculo de cap semestral.
- Paneles condicionados por permisos (revisión de servicios, proveedores, activos).

Rutas principales:
- `/select-unit/` (selección de unidad)
- `/home/` (dashboard)
- `/unit_budget/` (detalle de presupuesto)

### Servicios Externos (`service_purchases`)
- Crear solicitud guiada por proveedor (`/service-purchases/new/…`).
- Listado por unidad: `/service-purchases/requests/`.
- Detalle/edición/confirmación de solicitud.
- Bandeja de revisión: `/service-purchases/review/`.
- Historial global: `/service-purchases/global_history/`.

Notas:
- El modelo contempla un flujo más completo (firmas/pagos), aunque partes pueden estar en evolución.

### Proveedores (`suppliers`)
- Alta y edición de proveedores.
- Solicitudes de cambio (CREATE/UPDATE) y bandeja de revisión:
  - `/suppliers/requests/`, `/suppliers/review_inbox/`.

### Activos (`assets`)
- Solicitudes de activos por unidad y detalle/edición.
- Bandeja de revisión por rol:
  - COES: solicitudes en revisión.
  - Finanzas: revisión de líneas y “finalizar propuesta”.
- Catálogo anual de activos (AnnualAsset) y detalle por unidad ejecutora.

Rutas principales:
- `/assets/new/` (nueva solicitud)
- `/assets/unit-requests/` (solicitudes de mi unidad)
- `/assets/review_inbox/` (bandeja COES/Finanzas)
- `/assets/annual-assets/<id>/` (detalle de activo anual)
- `/assets/annual-assets/new/` (crear activo anual)

### Finanzas (`finances`)
- Movimientos económicos (`EconomicMovement`) por unidad/categoría (SERVICES/ASSETS/SUPPLIES).
- Cálculo de montos disponibles por categoría + resumen de presupuesto usado en el dashboard.

### Auditoría (`audit`)
- Bitácora central (`AuditLog`) para registrar acciones (p.ej. solicitudes de pago, decisiones de revisión).

---

## Unidades ejecutoras

Las unidades ejecutoras son exclusivamente instancias de la FEUCR.

- Tipos:
  - Asociaciones
  - Órganos de la FEUCR
  - Comisiones

Cada unidad ejecutora está asociada a una **afiliación** (clasificación), que se usa para ordenar,
agrupar y reportar información.

Las afiliaciones pueden representar, por ejemplo:
- Asociaciones de Ciencias Básicas
- Asociaciones de Ciencias Sociales
- Asociaciones de Ciencias Económicas
- Asociaciones de Ciencias de la Salud
- Asociaciones de Artes y Letras
- Asociaciones de Ingeniería
- Asociaciones de Sedes y Recintos
- Órganos institucionales
- Consejos de Asociaciones
- Comisiones
- O cualquier otra categoría que se defina en el futuro.

Esto permite agrupar asociaciones por área, órganos por tipo institucional y mantener flexibilidad
para agregar nuevas clasificaciones sin cambiar el modelo.

---

## Roles

- REQUESTER:
  - Crea y envía solicitudes de su(s) unidad(es) ejecutora(s).
- APPROVER (Secretaría de Finanzas):
  - Revisa solicitudes.
  - Aprueba, rechaza o solicita cambios.
  - Aprueba proveedores.
- CONTROLLER (Contraloría Estudiantil):
  - Supervisa, revisa y genera reportes.
  - No aprueba ni rechaza.
- ADMIN:
  - Administración técnica del sistema.

Notas:
- Un usuario puede pertenecer a más de una unidad ejecutora simultáneamente.
- Los permisos se aplican por rol y por unidad (según corresponda).

---

## Presupuesto

- Cada unidad ejecutora tiene un presupuesto anual.
- El sistema **bloquea** solicitudes si el presupuesto disponible no es suficiente.
- Regla institucional (v1):
  - Antes del 1 de julio: solo puede ejecutarse hasta el **70%** del presupuesto anual.
  - A partir del 1 de julio: se desbloquea el 30% restante (se permite el 100%).

---

## Solicitudes de compra (servicios externos)

### Flujo (estados)

El flujo puede evolucionar, pero el modelo contempla (entre otros):
- DRAFT
- UNDER_COES_REVIEW
- UNDER_SF_REVIEW
- REQUEST_CHANGES
- AWAITING_*_SIGNATURE
- APPROVED
- PAYMENT_REQUESTED / PAYMENT_PROCESSED
- REJECTED
- CANCELLED

Transiciones esperadas:
- DRAFT → SUBMITTED
- SUBMITTED → UNDER_REVIEW
- UNDER_REVIEW → APPROVED | REJECTED | REQUEST_CHANGES
- REQUEST_CHANGES → DRAFT (para corregir y reenviar)
- (según permisos) SUBMITTED/UNDER_REVIEW → CANCELLED

### Datos mínimos de una solicitud

- Unidad ejecutora.
- Solicitante (requested_by) y creador (created_by).
- Afiliación (derivada de la unidad ejecutora).
- Categoría/etiqueta (ej: impresión, alimentación, entretenimiento).
- Descripción y justificación.
- Montos: subtotal, impuesto (IVA), total.
- Proveedor (aprobado o pendiente).
- Cuenta IBAN (derivada del proveedor).
- Cédula jurídica (derivada del proveedor).
- Historial de decisiones (aprobación, rechazo, solicitar cambios).
- Registro de orden de compra al aprobar (emitida por Secretaría).

### Cotizaciones

- No se adjuntan cotizaciones como archivos.
- Se captura el **resultado de la cotización** en el formulario (información estructurada).

---

## Proveedores

- Existe un catálogo de proveedores para reutilizar información al crear solicitudes.
- Estado del proveedor:
  - PENDING_REVIEW (propuesto o modificado, pendiente de revisión)
  - APPROVED (aprobado por Secretaría)
  - REJECTED / INACTIVE (según definiciones del proyecto)

### Creación y modificación de proveedores

- Los usuarios con rol REQUESTER pueden:
  - Proponer un proveedor nuevo (creación en estado PENDING_REVIEW).
  - Solicitar modificaciones a un proveedor existente (lo que lo devuelve a estado PENDING_REVIEW).
- Todas las creaciones y modificaciones de proveedores requieren revisión y aprobación por parte de la Secretaría de Finanzas.

Cada propuesta de proveedor (nueva o modificación) mantiene trazabilidad:
- Quién la propuso.
- Quién la aprobó o rechazó.
- Fecha de creación.
- Fecha de decisión.

### Uso en solicitudes

- Se permite:
  - Enviar una solicitud con proveedor PENDING_REVIEW.
  - Pero **no se permite aprobar** la solicitud hasta que el proveedor esté APPROVED.

### Seguimiento e historial

- El sistema mantiene un historial de contrataciones por proveedor a partir de las solicitudes aprobadas.
- A partir de este historial se puede obtener, por ejemplo:
  - Última fecha de servicio prestado por el proveedor.
  - Número de servicios contratados.
  - Monto total contratado a un proveedor en un período.

---

## Transparencia (futuro)

En una versión futura se publicará un portal para consultar por unidad ejecutora:
- Historial de solicitudes aprobadas.
- Montos y categorías.
- Proveedor visible públicamente.

---

## Tecnologías

- Django
- PostgreSQL
- Docker + Docker Compose
- Git + GitHub

---

## Levantar el proyecto con Docker (desarrollo)

Requisitos:
- Docker
- Docker Compose (plugin `docker compose`)

### 1) Crear el archivo `.env`

Recomendado (para fijar credenciales y no depender de defaults):

- `cp .env.example .env`

Si necesitas cambiar credenciales/puerto, edita `.env`.

### 2) Construir y levantar los contenedores

- `docker compose up --build`

La app queda en `http://localhost:8000/` (admin: `http://localhost:8000/admin/`).

### 3) Migraciones y usuario admin

En otra terminal:

- `docker compose exec web python manage.py migrate`
- `docker compose exec web python manage.py createsuperuser`

Comandos útiles:
- `docker compose exec web python manage.py makemigrations`
- `docker compose exec web python manage.py check`
- `docker compose exec web python manage.py test`

### (Opcional) Bajar contenedores

- `docker compose down`

---

## Hoja de ruta

### Sprint 1 — Core

- Modelos:
  - ExecutingUnit
  - Affiliation
  - Membership
  - ExpenseCategory
- Roles y permisos base.
- Admin básico para gestión interna.

### Sprint 2 — Proveedores

- Modelo Supplier con estado (PENDING_REVIEW / APPROVED / etc.).
- Formularios y validaciones.
- Flujo de aprobación por Secretaría de Finanzas.

### Sprint 3 — Solicitudes (servicios externos)

- Crear/editar borrador (DRAFT).
- Enviar solicitud (SUBMITTED).
- Captura del resultado de cotización (sin adjuntos).
- Consecutivo interno de solicitud.

### Sprint 4 — Revisión y decisiones

- Bandeja de revisión (Secretaría).
- Solicitar cambios (REQUEST_CHANGES) y comentarios.
- Rechazar con motivo (REJECTED).
- Aprobar (APPROVED) y registrar/emitir orden de compra.

### Sprint 5 — Presupuesto y reglas de ejecución

- Presupuesto anual por unidad.
- Bloqueo por insuficiencia presupuestaria.
- Implementar regla 70% antes de julio / 100% después de julio.
- Reportes básicos para Contraloría (lectura y exportación).

### Versión 2 (objetivo tentativo)

- Solicitudes de “ahorro”.
- Regla: si no se solicita ahorro, parte del remanente del primer semestre pasa a un fondo “remanente”.
- Reportes extendidos.

---

## Testing (mínimo recomendado para v1)

- Regla de presupuesto:
  - Antes de julio: bloquear si excede 70%.
  - Después de julio: permitir hasta 100%.
  - Bloquear por presupuesto insuficiente.
- Proveedores:
  - Permitir enviar solicitud con proveedor PENDING_REVIEW.
  - Bloquear aprobación si proveedor no está APPROVED.
- Workflow:
  - Validar transiciones correctas (REQUEST_CHANGES, REJECTED con motivo, etc.).
- Permisos:
  - REQUESTER solo su unidad.
  - Secretaría puede ver y decidir.
  - Contraloría solo lectura/reportes.

---

## Flujo de trabajo (Git)

- main: estable
- develop: integración
- feature/<tema>: desarrollo
- PRs hacia develop con revisión
