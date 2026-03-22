# service_purchases/services.py
from ast import Raise
from decimal import Decimal

from django.core.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from assets.models import AssetRequestLine
from audit.services import audit_log
from core.models import AnnualBudget, Category, ExecutingUnit, SpecialMembership
from core.queries import get_category
from core.utils import parse_decimal
from finances.models import EconomicMovement
from service_purchases.utils import check_decimal_non_negative, check_spr_fields_not_empty
from suppliers.queries import get_supplier
from suppliers.services_hacienda import HaciendaError, fetch_hacienda_payload, hacienda_allows_purchase
from .models import ServicePurchaseRequest
from finances.services import create_economic_movement

ERR_NOT_AUTHORIZED = "No tiene autorización"


def _require_hacienda_allows_supplier_purchase(*, supplier) -> None:
    payload = fetch_hacienda_payload(supplier.id_number)
    ok, msg = hacienda_allows_purchase(payload)
    if not ok:
        raise ValidationError(f"Hacienda: {msg}")

# -----------------------------
# 2. Gestión de Solicitudes (Lado Solicitante)
# -----------------------------






@transaction.atomic
def submit_request(spr: ServicePurchaseRequest, user):
    if not is_spr_draft_or_request_changes(spr_id=spr.id):
        raise ValidationError("Solo se puede enviar una solicitud desde DRAFT o REQUEST_CHANGES.")

    spr.full_clean()
    _require_supplier_approved(spr)
    _require_hacienda_allows_supplier_purchase(supplier=spr.supplier)
    _require_category_matches_supplier(spr)

    dt = timezone.now()
    _ensure_budget_available(spr, dt=dt)

    spr.status = ServicePurchaseRequest.UNDER_COES_REVIEW
    spr.updated_at = dt
    spr.save(update_fields=["status", "updated_at"])

    audit_log(
        actor=user,
        target=spr,
        action="submit",
        note="Solicitud de orden de compra enviada para revisión.",
    )
    return spr


@transaction.atomic
def create_spr_draft(
    *,
    user,
    unit,
    supplier_id: int,
    category_id: int,
    description: str,
    justification: str,
    subtotal: str,
) -> ServicePurchaseRequest:
    supplier = get_supplier(supplier_id=supplier_id)
    category = get_category(category_id=category_id)

    # Regla de negocio: solo se permite crear borrador si Hacienda permite comprarle.
    _require_hacienda_allows_supplier_purchase(supplier=supplier)

    subtotal_dec = parse_decimal(subtotal)
    check_decimal_non_negative(value=subtotal_dec)

    tax_dec = (subtotal_dec * Decimal("0.02")).quantize(Decimal("0.01"))
    total_dec = subtotal_dec + tax_dec

    check_spr_fields_not_empty(
        category_id=category_id,
        description=description,
        justification=justification,
        subtotal=subtotal,
    )

    spr = ServicePurchaseRequest(
        executing_unit=unit,
        supplier=supplier,
        status=ServicePurchaseRequest.DRAFT,
        category=category,
        description=description.strip(),
        justification=justification.strip(),
        subtotal=subtotal_dec,
        tax_amount=tax_dec,
        total=total_dec,
        requester_note="",
        purchase_order_number="",
        updated_at=timezone.now(),
    )
    spr.full_clean()
    spr.save()

    create_economic_movement(
        executing_unit=unit,
        kind=EconomicMovement.RESERVATION,
        budget_category=EconomicMovement.SERVICES,
        amount=-total_dec,  # reserva impacta disponible (negativo)
        description=f"Reserva para solicitud de compra #{spr.id}",
        target=spr,
    )

    audit_log(
        actor=user,
        target=spr,
        action="create",
        note="Solicitud de orden de compra creada.",
    )

    return spr


@transaction.atomic
def update_spr(
    *,
    user,
    spr: ServicePurchaseRequest,
    category_id: str,
    description: str,
    justification: str,
    subtotal: str,
) -> ServicePurchaseRequest:
    if spr.status not in (ServicePurchaseRequest.DRAFT, ServicePurchaseRequest.REQUEST_CHANGES):
        raise ValidationError("Solo se puede editar una solicitud en estado borrador.")

    check_spr_fields_not_empty(
        category_id=category_id,
        description=description,
        justification=justification,
        subtotal=subtotal,
    )

    category = get_category(category_id=int(category_id))
    old_total = spr.total

    subtotal_dec = parse_decimal(subtotal)
    check_decimal_non_negative(value=subtotal_dec)

    tax_dec = (subtotal_dec * Decimal("0.02")).quantize(Decimal("0.01"))
    total_dec = subtotal_dec + tax_dec

    spr.category = category
    spr.description = description.strip()
    spr.justification = justification.strip()
    spr.subtotal = subtotal_dec
    spr.tax_amount = tax_dec
    spr.total = total_dec
    spr.updated_at = timezone.now()
    spr.full_clean()
    spr.save()

    diff = (total_dec - old_total).quantize(Decimal("0.01"))
    if diff != 0:
        create_economic_movement(
            executing_unit=spr.executing_unit,
            kind=EconomicMovement.RESERVATION,
            budget_category=EconomicMovement.SERVICES,
            amount=-diff,  # si sube total, baja más disponible; si baja, libera
            description=f"Ajuste de reserva por actualización de solicitud #{spr.id}",
            target=spr,
        )

    audit_log(
        actor=user,
        target=spr,
        action="update",
        note="Solicitud de orden de compra actualizada.",
    )

    return spr


@transaction.atomic
def cancel_spr(
    *,
    user,
    spr: ServicePurchaseRequest,
    note: str = "",
) -> ServicePurchaseRequest:
    if spr.status not in (ServicePurchaseRequest.DRAFT, ServicePurchaseRequest.REQUEST_CHANGES):
        raise ValidationError("No se puede cancelar una solicitud ya decidida.")

    balance = spr.spr_reservations_balance()  # ≤ 0 con tu convención

    spr.status = ServicePurchaseRequest.CANCELLED
    spr.updated_at = timezone.now()
    spr.save(update_fields=["status", "updated_at"])

    if balance != 0:
        create_economic_movement(
            executing_unit=spr.executing_unit,
            kind=EconomicMovement.RESERVATION,
            budget_category=EconomicMovement.SERVICES,
            amount=-balance,  # libera toda la reserva (si balance es -X, crea +X)
            description=f"Cancelación de solicitud de compra #{spr.id}",
            target=spr,
        )

    audit_log(
        actor=user,
        target=spr,
        action="cancel",
        note=f"Solicitud de orden de compra cancelada: {note}",
    )

    return spr




# -----------------------------
# 3. Reglas de Negocio y Validación Presupuestaria
# -----------------------------

def is_spr_draft_or_request_changes(*, spr_id: int) -> bool:
    return ServicePurchaseRequest.objects.filter(
        pk=spr_id,
        status__in=[
            ServicePurchaseRequest.DRAFT,
            ServicePurchaseRequest.REQUEST_CHANGES,
        ],
    ).exists()



def _require_supplier_approved(spr: ServicePurchaseRequest):
    s = spr.supplier
    if not s.is_active:
        raise ValidationError("Proveedor inactivo.")

def _require_category_matches_supplier(spr: ServicePurchaseRequest):
    if spr.supplier_id and spr.category_id:
        if hasattr(spr.supplier, "categories"):
            if not spr.supplier.categories.filter(id=spr.category_id).exists():
                raise ValidationError("La categoría seleccionada no pertenece al proveedor.")

def _committed_amount(executing_unit_id: int, year: int, include_pending: bool = True):
    statuses = [ServicePurchaseRequest.APPROVED]
    if include_pending:
        statuses += [
            ServicePurchaseRequest.UNDER_COES_REVIEW, 
            ServicePurchaseRequest.UNDER_SF_REVIEW, 
            ServicePurchaseRequest.AWAITING_SF_SIGNATURE, 
            ServicePurchaseRequest.AWAITING_PRESIDENT_SIGNATURE
        ]

    qs = ServicePurchaseRequest.objects.filter(
        executing_unit_id=executing_unit_id,
        created_at__year=year,
        status__in=statuses,
    )
    agg = qs.aggregate(total=Sum("total"))
    return agg["total"] or Decimal("0.00")




def _ensure_budget_available(spr: ServicePurchaseRequest, dt=None):
    dt = dt or timezone.now()
    year = dt.year

    budget = AnnualBudget.objects.filter(
        executing_unit=spr.executing_unit,
        year=year,
        is_active=True,
    ).first()

    if not budget:
        raise ValidationError(f"No existe presupuesto activo para {spr.executing_unit} en {year}.")

    cap = budget.cap_for_date(dt)
    committed = _committed_amount(spr.executing_unit_id, year, include_pending=True)
    available = cap - committed

    if spr.total > available:
        raise ValidationError(
            f"Presupuesto insuficiente. Disponible {available} (cap {cap}, comprometido {committed})."
        )


# -----------------------------
# 4. Flujo de Revisión y Aprobaciones (COES / SF / Presidencia)
# -----------------------------

@transaction.atomic
def coes_approve(spr: ServicePurchaseRequest, user):
    if spr.status != ServicePurchaseRequest.UNDER_COES_REVIEW:
        raise ValidationError("Solo se puede enviar a aprobación de finanzas desde UNDER_REVIEW.")

    audit_log(
        actor=user,
        target=spr,
        action="coes_approve",
        note="Solicitud de orden de compra aprobada por CoEs.",
    )

    spr.status = ServicePurchaseRequest.UNDER_SF_REVIEW
    spr.save(update_fields=["status", "updated_at"])
    return spr

@transaction.atomic
def sf_approve(spr: ServicePurchaseRequest, user, purchase_order_number: str):
    if spr.status != ServicePurchaseRequest.UNDER_SF_REVIEW:
        raise ValidationError("Solo se puede enviar a firmar desde UNDER_SF_REVIEW.")

    if not purchase_order_number or not purchase_order_number.strip():
        raise ValidationError("El número de orden de compra es requerido para aprobar.")

    audit_log(
        actor=user,
        target=spr,
        action="sf_approve",
        note="Solicitud de orden de compra aprobada por Finanzas y enviada a firma.",
    )

    spr.status = ServicePurchaseRequest.AWAITING_SF_SIGNATURE
    spr.purchase_order_number = purchase_order_number
    spr.save(update_fields=["status", "updated_at", "purchase_order_number"])
    return spr


@transaction.atomic
def sf_sign(spr: ServicePurchaseRequest, user):
    if spr.status != ServicePurchaseRequest.AWAITING_SF_SIGNATURE:
        raise ValidationError("Solo se puede firmar desde AWAITING_SF_SIGNATURE.")

    audit_log(
        actor=user,
        target=spr,
        action="sf_sign",
        note="Solicitud de orden de compra firmada por Finanzas y enviada a Presidencia.",
    )
    spr.status = ServicePurchaseRequest.AWAITING_PRESIDENT_SIGNATURE
    spr.save(update_fields=["status" , "updated_at"])
    return spr


@transaction.atomic
def president_sign(spr: ServicePurchaseRequest, user):
    if spr.status != ServicePurchaseRequest.AWAITING_PRESIDENT_SIGNATURE:
        raise ValidationError("Solo se puede firmar desde AWAITING_PRESIDENT_SIGNATURE.")

    audit_log(
        actor=user,
        target=spr,
        action="president_sign",
        note="Solicitud de orden de compra firmada por Presidencia y aprobada.",
    )

    spr.status = ServicePurchaseRequest.APPROVED
    spr.save(update_fields=["status" , "updated_at"])


    reserved = spr.spr_reservations_balance()  # ≤ 0 con tu convención

    create_economic_movement(
        executing_unit=spr.executing_unit,
        kind=EconomicMovement.COMITMENT,
        budget_category=EconomicMovement.SERVICES,
        amount=reserved,  # convierte reserva en compromiso (si balance es -X, crea compromiso +X)
        description=f"Compromiso para solicitud de compra #{spr.id}",
        target=spr,
    )

    create_economic_movement(
        executing_unit=spr.executing_unit,
        kind=EconomicMovement.RESERVATION,
        budget_category=EconomicMovement.SERVICES,
        amount=-reserved,  # libera la reserva original (si balance es -X, crea compromiso +X)
        description=f"Reserva liberada para solicitud de compra #{spr.id}",
        target=spr,
    )
    return spr




@transaction.atomic
def request_changes(*, spr: ServicePurchaseRequest, user, note: str, permission: str):
    note = (note or "").strip()
    if not note:
        raise ValidationError("Debe indicar una nota para solicitar cambios.")

    prefix = "COES" if permission == SpecialMembership.CONTROLLER_REVIEWER else "Finanzas"
    
    audit_log(
        target=spr,
        action="request_changes",
        note=f"Cambios solicitados por {prefix}: {note}",
        actor=user
    )
    spr.status = ServicePurchaseRequest.REQUEST_CHANGES
    spr.updated_at = timezone.now()
    spr.save(update_fields=["status", "updated_at"])


@transaction.atomic
def reject(*, spr: ServicePurchaseRequest, user, note: str, permission: str):
    note = (note or "").strip()

    prefix = "COES" if permission == SpecialMembership.CONTROLLER_REVIEWER else "Finanzas"

    note = (note or "").strip()
    if not note:
        raise ValidationError("Debe indicar el motivo del rechazo.")

    audit_log(
        target=spr,
        action="reject",
        note=f"Solicitud de orden de compra rechazada por {prefix}: {note}",
        actor=user
    )
    spr.status = ServicePurchaseRequest.REJECTED
    spr.updated_at = timezone.now()
    spr.save(update_fields=["status", "updated_at"])

    spr_reservations_balance = spr.spr_reservations_balance()  # ≤ 0 con tu convención

    create_economic_movement(
        executing_unit=spr.executing_unit,
        kind=EconomicMovement.RESERVATION,
        budget_category=EconomicMovement.SERVICES,
        amount=-spr_reservations_balance,  # libera la reserva (si balance es -X, crea +X
        description=f"Reserva liberada por rechazo de solicitud de compra #{spr.id}",
        target=spr,
        )


@transaction.atomic
def process_payment(*, spr: ServicePurchaseRequest, user, permission: str):
    if permission == SpecialMembership.FINANCES_SIGNER:
        audit_log(
            target=spr,
            action="process_payment",
            note="Solicitud de orden de compra procesada para pago.",
            actor=user
        )
        spr.status = ServicePurchaseRequest.PAYMENT_PROCESSED
        spr.updated_at = timezone.now()
        spr.save(update_fields=["status", "updated_at"])



    create_economic_movement(
        executing_unit=spr.executing_unit,
        kind=EconomicMovement.COMITMENT,
        budget_category=EconomicMovement.SERVICES,
        amount=-spr.total,  # reversa el compromiso (si total es X, crea movimiento -X)
        description=f"Reversión de compromiso por pago de solicitud de compra #{spr.id}",
        target=spr,
    )


    create_economic_movement(
        executing_unit=spr.executing_unit,
        kind=EconomicMovement.EXECUTED,
        budget_category=EconomicMovement.SERVICES,
        amount=spr.total,  # registra el gasto real (si total es X, crea movimiento +X)
        description=f"Gasto registrado por pago de solicitud de compra #{spr.id}",
        target=spr,
    )








# -----------------------------
# 5. Review Orchestration (UI / Permissions)
# -----------------------------

def get_review_permission(*, user, active_unit) -> str:
    try:
        special_membership = SpecialMembership.objects.get(
            Membership__user=user,
            Membership__executing_unit=active_unit,
            Membership__is_active=True,
        )
    except SpecialMembership.DoesNotExist as exc:
        raise ValidationError(ERR_NOT_AUTHORIZED) from exc

    permission = special_membership.permission
    valid_permissions = (
        SpecialMembership.CONTROLLER_REVIEWER,
        SpecialMembership.FINANCES_REVIEWER,
        SpecialMembership.FINANCES_SIGNER,
        SpecialMembership.PRESIDENCY_SIGNER,
    )
    if permission not in valid_permissions:
        raise ValidationError(ERR_NOT_AUTHORIZED)
    return permission


def apply_review_action(
    *,
    spr: ServicePurchaseRequest,
    user,
    permission: str,
    action: str,
    purchase_order_number: str = "",
    reviewer_note: str = "",
):
    action = (action or "").strip()

    _maybe_update_purchase_order_number(
        spr=spr,
        permission=permission,
        action=action,
        purchase_order_number=purchase_order_number,
    )

    if action == "approve":
        return _handle_approve_action(spr=spr, user=user, permission=permission, purchase_order_number=purchase_order_number)

    if action == "sign":
        return _handle_sign_action(spr=spr, user=user, permission=permission)

    if action == "request_changes":
        return _handle_request_changes_action(spr=spr, user=user, permission=permission, reviewer_note=reviewer_note)

    if action == "reject":
        return _handle_reject_action(spr=spr, user=user, permission=permission, reviewer_note=reviewer_note)

    if action == "process_payment":
        process_payment(spr=spr, user=user, permission=permission)
        return True, None

    return False, None


def _handle_approve_action(*, spr, user, permission, purchase_order_number):
    if permission == SpecialMembership.CONTROLLER_REVIEWER:
        coes_approve(spr, user)
        return True, None
    if permission in (SpecialMembership.FINANCES_REVIEWER, SpecialMembership.FINANCES_SIGNER) and spr.status == ServicePurchaseRequest.UNDER_SF_REVIEW:
        sf_approve(spr, user, purchase_order_number)
        return True, None
    if permission == SpecialMembership.PRESIDENCY_SIGNER and spr.status == ServicePurchaseRequest.AWAITING_PRESIDENT_SIGNATURE:
        president_sign(spr, user)
        return True, None
    return False, None


def _handle_sign_action(*, spr, user, permission):
    if permission == SpecialMembership.FINANCES_SIGNER and spr.status == ServicePurchaseRequest.AWAITING_SF_SIGNATURE:
        sf_sign(spr, user)
        return True, None
    if permission == SpecialMembership.PRESIDENCY_SIGNER and spr.status == ServicePurchaseRequest.AWAITING_PRESIDENT_SIGNATURE:
        president_sign(spr, user)
        return True, None
    raise PermissionDenied("No tiene permiso para firmar esta solicitud en su estado actual.")


def _handle_request_changes_action(*, spr, user, permission, reviewer_note):
    if (permission == SpecialMembership.CONTROLLER_REVIEWER and spr.status == ServicePurchaseRequest.UNDER_COES_REVIEW) or (permission in (SpecialMembership.FINANCES_REVIEWER, SpecialMembership.FINANCES_SIGNER) and spr.status == ServicePurchaseRequest.UNDER_SF_REVIEW):
        if not (reviewer_note or "").strip():
            return False, "Debe indicar una nota para solicitar cambios."
        request_changes(spr=spr, user=user, note=reviewer_note, permission=permission)
        return True, None
    raise PermissionDenied("No tiene permiso para solicitar cambios en esta solicitud en su estado actual.")


def _handle_reject_action(*, spr, user, permission, reviewer_note):
    if (permission == SpecialMembership.CONTROLLER_REVIEWER and spr.status == ServicePurchaseRequest.UNDER_COES_REVIEW) or (permission in (SpecialMembership.FINANCES_REVIEWER, SpecialMembership.FINANCES_SIGNER) and spr.status==ServicePurchaseRequest.UNDER_SF_REVIEW):
        reject(spr=spr, user=user, note=reviewer_note, permission=permission)
        return True, None
    raise PermissionDenied("No tiene permiso para rechazar esta solicitud en su estado actual.")



def can_edit_purchase_order_number(*, permission: str, spr: ServicePurchaseRequest) -> bool:
    return (
        spr.status == ServicePurchaseRequest.UNDER_SF_REVIEW
        and permission in (SpecialMembership.FINANCES_REVIEWER, SpecialMembership.FINANCES_SIGNER)
    )


def update_purchase_order_number(*, spr: ServicePurchaseRequest, purchase_order_number: str) -> ServicePurchaseRequest:
    po = (purchase_order_number or "").strip()
    if po != (spr.purchase_order_number or ""):
        spr.purchase_order_number = po
        spr.save(update_fields=["purchase_order_number", "updated_at"])
    return spr


def _maybe_update_purchase_order_number(*, spr, permission, action, purchase_order_number):
    if action in ("save_po", "approve") and can_edit_purchase_order_number(permission=permission, spr=spr):
        update_purchase_order_number(spr=spr, purchase_order_number=purchase_order_number)