# suppliers/services.py
from django.core.exceptions import ValidationError
from django.db import transaction

from audit.services import audit_log
from core.models import Category
from core.services import get_active_executing_unit, get_active_executing_unit_by_id
from .models import SupplierDraft, SupplierChangeRequest, Supplier





#Cuando se apruebe debería notficarle a todos los que solicitaron crear este proveedor
@transaction.atomic
def create_supplier_create_request(*, user, unit, data: dict, category_ids: list[int] | None = None):
    """
    Crea:
    - SupplierDraft con los datos
    - SupplierChangeRequest(action=CREATE, status=SUBMITTED)
    """
    category_ids = category_ids or []

    draft = SupplierDraft.objects.create(
        legal_name=data.get("legal_name", "").strip(),
        trade_name=data.get("trade_name", "").strip(),
        id_number=data.get("id_number", "").strip(),
        province=data.get("province", SupplierDraft.SAN_JOSE),
        iban=data.get("iban", "").strip(),
        email=data.get("email", "").strip(),
        phone_number=data.get("phone_number", "").strip(),
        created_by=user,
    )

    
    if not category_ids:
        raise ValidationError({"categories": "Debe seleccionar al menos una categoría."})

    cats = Category.objects.filter(id__in=category_ids)
    draft.categories.set(cats)

    # Si ya existe un Supplier con esa cédula, no dejamos CREATE (esto sería UPDATE en el futuro)
    if Supplier.objects.filter(id_number=draft.id_number).exists():
        raise ValidationError({"id_number": "Ya existe un proveedor con esta cédula. Solicitá modificación en su lugar."})

    req = SupplierChangeRequest.objects.create(
        action=SupplierChangeRequest.CREATE,
        status=SupplierChangeRequest.UNDER_REVIEW,
        supplier=None,
        draft=draft,
        executing_unit=unit,
        requester_note=data.get("requester_note", "").strip(),
    )

    audit_log(
        actor=user,
        action="Created",
        target=req,
        note="Creación de solicitud de creación de proveedor.",
    )

    return req


def create_supplier_update_request(*, user, supplier: Supplier, data: dict, executing_unit_id: int, category_ids: list[int] | None = None):
    """
    Crea:
    - SupplierDraft con los datos
    - SupplierChangeRequest(action=UPDATE, status=SUBMITTED)
    """
    category_ids = category_ids or []

    executing_unit = get_active_executing_unit_by_id(executing_unit_id)

    draft = SupplierDraft.objects.create(
        legal_name=data.get("legal_name", supplier.legal_name).strip(),
        trade_name=data.get("trade_name", supplier.trade_name).strip(),
        id_number=supplier.id_number.strip(),
        province=data.get("province", supplier.province),
        iban=data.get("iban", supplier.iban).strip(),
        email=data.get("email", supplier.email).strip(),
        phone_number=data.get("phone_number", supplier.phone_number).strip(),
        created_by=user,
    )

    if not category_ids:
        raise ValidationError({"categories": "Debe seleccionar al menos una categoría."})

    cats = Category.objects.filter(id__in=category_ids)
    draft.categories.set(cats)

    # Nota: en UPDATE no permitimos cambiar la cédula.

    req = SupplierChangeRequest.objects.create(
        action=SupplierChangeRequest.UPDATE,
        status=SupplierChangeRequest.UNDER_REVIEW,
        supplier=supplier,
        draft=draft,
        executing_unit=executing_unit,
        requester_note=data.get("requester_note", "").strip(),
    )

    audit_log(
        actor=user,
        action="Created",
        target=req,
        note=f"Creación de solicitud de actualización de proveedor (ID {supplier.id}).",
    )

    return req





def approve_supplier_change_request(*, user, change_request: SupplierChangeRequest):
    """
    Aprueba un SupplierChangeRequest.
    Si es CREATE, crea el Supplier oficial.
    Si es UPDATE, actualiza el Supplier oficial.
    """
    if not change_request.status == SupplierChangeRequest.UNDER_REVIEW:
        raise ValidationError("Solo se pueden aprobar solicitudes en estado UNDER_REVIEW.")
    
    if change_request.action == SupplierChangeRequest.CREATE:
        supplier = create_supplier(
            user=user,
            legal_name=change_request.draft.legal_name,
            trade_name=change_request.draft.trade_name,
            id_number=change_request.draft.id_number,
            province=change_request.draft.province,
            iban=change_request.draft.iban,
            email=change_request.draft.email,
            phone_number=change_request.draft.phone_number,
            categories=list(change_request.draft.categories.all()),
            approved_by=user,
        )
        change_request.supplier = supplier
        change_request.status = SupplierChangeRequest.APPROVED
        change_request.save()

    elif change_request.action == SupplierChangeRequest.UPDATE:
        if change_request.supplier is None:
            raise ValidationError("La solicitud de actualización no tiene un proveedor asociado.")
        
        update_supplier(
            user=user,
            supplier=change_request.supplier,
            legal_name=change_request.draft.legal_name,
            trade_name=change_request.draft.trade_name,
            id_number=change_request.draft.id_number,
            province=change_request.draft.province,
            iban=change_request.draft.iban,
            email=change_request.draft.email,
            phone_number=change_request.draft.phone_number,
            categories=list(change_request.draft.categories.all()),
        )
        change_request.status = SupplierChangeRequest.APPROVED
        change_request.save()

    audit_log(
        actor=user,
        action="Approved",
        target=change_request,
        note="Aprobación de solicitud de cambio de proveedor.",
    )
    

def update_supplier(*, 
    user,
    supplier: Supplier,
    legal_name: str,
    trade_name: str,
    id_number: str,
    province: str,
    iban: str,
    email: str,
    phone_number: str,
    categories: list[Category],
) -> Supplier:
    """
    Actualiza un Supplier oficial con los datos dados.
    """
    supplier.legal_name = legal_name
    supplier.trade_name = trade_name
    supplier.id_number = id_number
    supplier.province = province
    supplier.iban = iban
    supplier.email = email
    supplier.phone_number = phone_number
    supplier.save()
    supplier.categories.set(categories)

    audit_log(
        actor=user,
        action="Updated",
        target=supplier,
        note="Actualización de proveedor"
    )

    return supplier


def create_supplier(*,
    user,
    legal_name: str,
    trade_name: str,
    id_number: str,
    province: str,
    iban: str,
    email: str,
    phone_number: str,
    categories: list[Category],
    approved_by,
) -> Supplier:
    """
    Crea un Supplier oficial con los datos dados.
    """
    supplier = Supplier.objects.create(
        legal_name=legal_name,
        trade_name=trade_name,
        id_number=id_number,
        province=province,
        iban=iban,
        email=email,
        phone_number=phone_number,
        is_active=True,
        approved_by=approved_by,
    )
    supplier.categories.set(categories)

    audit_log(
        actor=user,
        action="Created",
        target=supplier,
        note="Creación de proveedor"
    )

    return supplier


def reject_supplier_change_request(*, 
    user,
    change_request: SupplierChangeRequest, 
    reason: str
    ):
    """
    Rechaza un SupplierChangeRequest.
    """
    if not change_request.status == SupplierChangeRequest.UNDER_REVIEW:
        raise ValidationError("Solo se pueden rechazar solicitudes en estado UNDER_REVIEW.")

    change_request.status = SupplierChangeRequest.REJECTED
    change_request.save()

    audit_log(
        actor=user,
        action="Rejected",
        target=change_request,
        note=f"Rechazo de solicitud de cambio de proveedor. Razón: {reason}",
    )


def request_changes_supplier_change_request(*, 
    user,
    change_request: SupplierChangeRequest, 
    reason: str
    ):
    """
    Solicita cambios en un SupplierChangeRequest.
    """
    if not change_request.status == SupplierChangeRequest.UNDER_REVIEW:
        raise ValidationError("Solo se pueden solicitar cambios en solicitudes en estado UNDER_REVIEW.")

    change_request.status = SupplierChangeRequest.CHANGES_REQUESTED
    change_request.save()

    audit_log(
        actor=user,
        action="Requested Changes",
        target=change_request,
        note=f"Solicitud de cambios en solicitud de cambio de proveedor. Razón: {reason}",
    )




def update_supplier_change_request(*,
    user,
    change_request: SupplierChangeRequest,
    data: dict,
    category_ids: list[int] | None = None
    ):
    """
    Actualiza el draft asociado a un SupplierChangeRequest.
    """
    draft = change_request.draft

    if change_request.status != SupplierChangeRequest.CHANGES_REQUESTED:
        raise ValidationError("Solo se pueden actualizar borradores de solicitudes que están en estado CHANGES_REQUESTED.")

    draft.legal_name = data.get("legal_name", draft.legal_name).strip()
    draft.trade_name = data.get("trade_name", draft.trade_name).strip()
    draft.id_number = change_request.draft.id_number  # No permitimos cambiar la cédula en una solicitud de actualización
    draft.province = data.get("province", draft.province)
    draft.iban = data.get("iban", draft.iban).strip()
    draft.email = data.get("email", draft.email).strip()
    draft.phone_number = data.get("phone_number", draft.phone_number).strip()
    draft.save()

    if category_ids is not None:
        cats = Category.objects.filter(id__in=category_ids)
        draft.categories.set(cats)

    audit_log(
        actor=user,
        action="Updated",
        target=draft,
        note="Actualización de borrador de solicitud de cambio de proveedor.",
    )

    change_request.status = SupplierChangeRequest.UNDER_REVIEW
    change_request.save()