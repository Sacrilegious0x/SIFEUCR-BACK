# SIFEUCR — Architecture

Este documento describe la estructura del sistema, modelos principales y reglas de negocio para desarrollo.

---

## Objetivo de v1

Implementar un sistema para:
- solicitudes de compra de **servicios externos**,
- control presupuestario anual por unidad ejecutora con regla 70% antes de julio,
- gestión y aprobación de proveedores,
- flujo de revisión/aprobación por Secretaría de Finanzas,
- supervisión y reportes por Contraloría Estudiantil.

---

## Dominios y apps

Recomendación de separación por dominio (no por rol):

- `core`
  - ExecutingUnit
  - Affiliation
  - Membership
  - ExpenseCategory
- `budgets`
  - Budget (anual)
- `suppliers`
  - Supplier (estado + datos fiscales)
  - SupplierChangeRequest (propuesta/edición con trazabilidad)
- `requests`
  - ServicePurchaseRequest (solicitudes)
  - Decision (historial de decisiones)
  - PurchaseOrder (registro/emisión de orden de compra)

Nota: el nombre final de apps puede variar, pero se debe conservar la separación conceptual.

---

## Modelos (conceptual)

### core.Affiliation
Clasificación flexible para unidades ejecutoras (ej. asociaciones por área, órganos institucionales, comisiones).

Campos sugeridos:
- `name` (unique)
- `type` (opcional: AREA, ORGANO, COMISION, OTRO)
- `is_active`
- timestamps

### core.ExecutingUnit
Unidad ejecutora (asociación u órgano).

Campos sugeridos:
- `name`
- `acronym` (unique)
- `unit_type` (ASSOCIATION | ORGAN)
- `affiliation` (FK)
- `is_active`
- timestamps

### core.Membership
Relación usuario ↔ unidad ejecutora con rol.

Campos sugeridos:
- `user` (AUTH_USER_MODEL)
- `executing_unit` (FK)
- `role` (REQUESTER | APPROVER | CONTROLLER | ADMIN)
- `is_active`
- `start_date`, `end_date` (opcionales)
- timestamps

Regla:
- Un usuario puede tener múltiples memberships simultáneamente.

### core.ExpenseCategory
Etiqueta del gasto para reportes y filtros (ej. impresión, alimentación, entretenimiento).

Campos sugeridos:
- `name` (unique)
- `is_active`
- timestamps

---

## Presupuesto

### budgets.Budget
Presupuesto anual por unidad ejecutora.

Campos sugeridos:
- `executing_unit` (FK)
- `year` (int)
- `allocated_amount` (decimal)
- timestamps

Constraint:
- único por (executing_unit, year)

### Regla 70% antes de julio
- Antes del 1 de julio:
  - el máximo ejecutable es: `allocated_amount * 0.70`
- A partir del 1 de julio:
  - el máximo ejecutable es: `allocated_amount * 1.00`

### Qué cuenta como “ejecución” en v1
Como v1 no registra pagos reales, el consumo presupuestario se calcula por:
- solicitudes en estado `APPROVED` con orden de compra emitida.

Definición v1:
- `committed_amount = sum(request.total)` para solicitudes con estado `APPROVED` (y/o con `purchase_order` emitida).
- `available_amount = allowed_cap - committed_amount`

Regla:
- El sistema bloquea aprobar/emitir orden de compra si `request.total > available_amount`.

---

## Proveedores

### suppliers.Supplier
Proveedor externo.

Campos sugeridos:
- `legal_name`
- `trade_name` (opcional)
- `id_type`, `id_number` (unique)
- `tax_regime` o `is_simplified_regime`
- `iban` (opcional)
- contacto (email/phone/address)
- `status`:
  - PENDING_REVIEW
  - APPROVED
  - REJECTED
  - INACTIVE
- timestamps
- `approved_by`, `approved_at` (si se guarda en el mismo modelo)

### suppliers.SupplierChangeRequest (recomendado)
Registro de solicitudes de alta/cambio de proveedor con trazabilidad.

Motivación:
- Permite que REQUESTER proponga proveedor o cambios sin alterar el registro aprobado.
- Mantiene trazabilidad completa: quién propuso y quién aprobó.

Campos sugeridos:
- `supplier` (FK nullable: si es alta nueva, puede ser null hasta crear Supplier)
- `action_type` (CREATE | UPDATE)
- `proposed_data` (JSON o campos duplicados para el cambio)
- `status` (PENDING | APPROVED | REJECTED)
- `requested_by` (user)
- `decided_by` (user nullable)
- `created_at`, `decided_at`
- `comment` (motivo / observaciones)

Regla v1:
- Se puede enviar una solicitud de compra con proveedor PENDING_REVIEW,
  pero NO se puede aprobar la solicitud hasta que el proveedor esté APPROVED.

---

## Solicitudes

### requests.ServicePurchaseRequest
Solicitud de compra de servicios externos.

Campos sugeridos:
- `executing_unit` (FK)
- `created_by` (user)
- `requested_by` (user)
- `supplier` (FK nullable)
- `category` (FK ExpenseCategory)
- `status`:
  - DRAFT
  - SUBMITTED
  - UNDER_REVIEW
  - REQUEST_CHANGES
  - APPROVED
  - REJECTED
  - CANCELLED
- `description`, `justification`
- montos: `subtotal`, `tax_amount`, `total`, `currency`
- cotización estructurada: `quote_summary`, `quote_date`, `quote_reference` (opcionales)
- timestamps: `created_at`, `submitted_at`, `updated_at`, `decided_at`

Reglas:
- No adjuntar cotizaciones como archivos; se guarda información estructurada.
- Bloqueo de aprobación si proveedor no está APPROVED.
- Bloqueo por presupuesto insuficiente según regla 70%/100%.

### requests.Decision
Historial de decisiones.

Campos sugeridos:
- `request` (FK)
- `decided_by` (user)
- `decision` (APPROVE | REJECT | REQUEST_CHANGES)
- `comment`
- `created_at`

### requests.PurchaseOrder
Registro de orden de compra al aprobar.

Campos sugeridos:
- `request` (OneToOne)
- `po_number` (consecutivo)
- `issued_by` (user)
- `issued_at`
- `notes` (opcional)

---

## Contraloría (CONTROLLER)

Permisos:
- Lectura global para reportes.
- Sin permisos de decisión (no aprobar, no rechazar, no solicitar cambios).
- Acceso a filtros y exportaciones.

---

## Historial de contrataciones por proveedor

En v1, el historial se obtiene a partir de:
- solicitudes en estado APPROVED (y/o con PurchaseOrder emitida),
- agrupadas por proveedor.

Métricas derivables:
- última fecha de servicio (máxima `issued_at` o `decided_at`)
- cantidad de contrataciones
- monto total en un período

No se requiere una tabla separada de “contrataciones” en v1.

---

## Testing recomendado (v1)

Cobertura mínima:
- Regla 70% antes de julio / 100% después de julio.
- Bloqueo por presupuesto insuficiente.
- Proveedor PENDING_REVIEW:
  - enviar solicitud permitido,
  - aprobar bloqueado.
- Transiciones válidas/invalidas del workflow.
- Permisos por rol (REQUESTER vs APPROVER vs CONTROLLER).

