# SIFEUCR API — v1

# SIFEUCR API — v1

## Base URL

Todas las rutas de esta documentación asumen el prefijo:

```
/api/v1
```

## Autenticación (JWT)

Los endpoints protegidos requieren el header:

```
Authorization: Bearer <access>
```

Nota importante: actualmente la “unidad activa” se guarda en `request.session`.
Si consumís el API desde Postman u otro cliente, asegurate de conservar cookies
(Postman lo hace con su cookie jar) para que la unidad activa persista entre requests.

### POST /auth/token/

Obtiene un par de tokens JWT (access + refresh).

**Auth requerida:** No

**Headers**

- `Content-Type: application/json`

**Body (JSON)**

- `username` (string, requerido)
- `password` (string, requerido)

**Respuesta 200 (JSON)**

- `access` (string)
- `refresh` (string)

### POST /auth/token/refresh/

Renueva el `access` usando `refresh`.

**Auth requerida:** No

**Body (JSON)**

- `refresh` (string, requerido)

**Respuesta 200 (JSON)**

- `access` (string)

### POST /auth/token/verify/

Verifica un token.

**Auth requerida:** No

**Body (JSON)**

- `token` (string, requerido)

**Respuesta 200:** sin body relevante.

### GET /auth/me/

Devuelve información del usuario autenticado y sus unidades.

**Auth requerida:** Sí

**Respuesta 200 (JSON)**

```json
{
	"id": 1,
	"username": "allan",
	"active_unit": {"id": 10, "name": "Unidad X"},
	"units": [{"id": 10, "name": "Unidad X"}]
}
```

### GET /auth/active-unit/

Devuelve unidad activa actual y unidades disponibles del usuario.

**Auth requerida:** Sí

**Respuesta 200 (JSON)**

```json
{
	"active_unit": {"id": 10, "name": "Unidad X"},
	"units": [{"id": 10, "name": "Unidad X"}]
}
```

### POST /auth/active-unit/

Setea la unidad activa en sesión.

**Auth requerida:** Sí

**Headers**

- `Content-Type: application/json`

**Body (JSON)**

```json
{ "unit_id": 10 }
```

**Respuesta 200 (JSON)**

```json
{ "ok": true, "active_unit": {"id": 10, "name": "Unidad X"} }
```

**Errores**

- `403 Forbidden`: si el usuario no tiene acceso a esa unidad.

## Core

### GET /core/dashboard/

Devuelve el dashboard para la unidad activa (permisos y montos de presupuesto).

**Auth requerida:** Sí

**Requiere unidad activa:** Sí (vía sesión)

**Respuesta 200 (JSON)**

Incluye:

- `unit` (object)
- `permissions` (object)
- `budget` (object: annual/semester/available)

**Errores**

- `409 Conflict`: si no hay unidad activa.

## Suppliers

Base path:

```
/suppliers
```

### GET /suppliers/

Listado de proveedores activos.

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Query params (opcionales)**

- `province` (string)
- `category` (int)
- `q` (string)

**Respuesta 200 (JSON)**

Array de `SupplierListSerializer`:

```json
[{"id": 1, "id_number": "...", "trade_name": "...", "province": "...", "iban": "..."}]
```

### GET /suppliers/<supplier_id>/details

Detalle de un proveedor aprobado.

**Auth requerida:** Sí

**Respuesta 200 (JSON)**

Mismo shape que `SupplierListSerializer`.

### GET /suppliers/new

Devuelve metadata para crear solicitud (categorías y provincias).

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Respuesta 200 (JSON)**

```json
{
	"active_unit": {"id": 10, "name": "Unidad X"},
	"categories": [{"id": 1, "name": "Categoria"}],
	"provinces": [["SAN JOSÉ", "San José"]]
}
```

### POST /suppliers/new

Crea una solicitud de inscripción (CREATE) para revisión.

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Body (JSON)** (`SupplierCreateRequestSerializer`)

- `id_number` (string, requerido)
- `legal_name` (string, requerido)
- `trade_name` (string, opcional)
- `email` (string, requerido)
- `phone_number` (string, opcional)
- `province` (string, requerido)
- `iban` (string, opcional)
- `category_ids` (array[int], opcional)

**Respuesta 201 (JSON)**

```json
{ "ok": true, "change_request_id": 123 }
```

### GET /suppliers/my_requests

Lista de solicitudes creadas por el usuario (en su unidad activa).

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Query params (opcionales)**

- `q` (string)

**Respuesta 200 (JSON)**

Lista paginada o array (según configuración) de `NewSupplierRequestListSerializer`.

### GET /suppliers/request/<request_id>/details

Detalle de una solicitud específica + logs de auditoría.

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Permisos:** dueño de la solicitud o finanzas.

**Respuesta 200 (JSON)**

```json
{
	"request": { "id": 123, "action": "CREATE", "status": "UNDER_REVIEW", "data": {"id_number": "..."} },
	"logs": []
}
```

### GET /suppliers/request/<request_id>/edit

Payload para editar una solicitud devuelta con `CHANGES_REQUESTED`.

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Permisos:** dueño de la solicitud.

### PATCH /suppliers/request/<request_id>/edit

Actualiza el draft de una solicitud en `CHANGES_REQUESTED` y la vuelve a `UNDER_REVIEW`.

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Permisos:** dueño de la solicitud.

**Body (JSON)**

- Si `action == CREATE`: `SupplierCreateRequestSerializer`
- Si `action == UPDATE`: `SupplierUpdateRequestSerializer`

### GET /suppliers/<supplier_id>/edit

Metadata para solicitar actualización (UPDATE) de un proveedor existente.

**Auth requerida:** Sí

### POST /suppliers/<supplier_id>/edit

Crea una solicitud de actualización (UPDATE).

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Body (JSON)** (`SupplierUpdateRequestSerializer`)

```json
{
	"legal_name": "...",
	"trade_name": "...",
	"id_number": "...",
	"iban": "...",
	"email": "...",
	"phone_number": "...",
	"province": "SAN JOSÉ",
	"category_ids": [1]
}
```

### GET /suppliers/review_inbox

Bandeja de entrada de solicitudes `UNDER_REVIEW`.

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Permisos:** finanzas.

**Query params (opcionales)**

- `q` (string)

### POST /suppliers/request/<pk>/review

Acción de revisión: aprobar / rechazar / solicitar cambios.

**Auth requerida:** Sí

**Requiere unidad activa:** Sí

**Permisos:** finanzas.

**Body (JSON)** (`ReviewSupplierChangeRequestSerializer`)

```json
{ "action": "approve", "reason": "" }
```

**Respuesta 200 (JSON)**

```json
{ "ok": true, "status": "APPROVED" }
```


