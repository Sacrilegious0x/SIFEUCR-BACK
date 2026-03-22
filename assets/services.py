


from decimal import Decimal

from django.utils import timezone
from django.forms import ValidationError
from assets.models import AnnualAsset, AssetRequest, AssetRequestLine
from assets.validations import check_ar_fields_not_empty
from audit.services import audit_log
from core.models import SpecialMembership
from django.db import transaction
from core.permissions import user_is_finances, user_is_controller
from finances.services import create_economic_movement
from finances.models import EconomicMovement


def create_asset_request(
        *,
        unit, 
        description, 
        user,
        justification,
    ):
    from .models import AssetRequest

    description = description.strip()
    if not description:
        raise ValueError("La descripción no puede estar vacía.")
    
    justification = justification.strip() 
    if not justification:
        raise ValueError("La justificación no puede estar vacía.")

    asset_request = AssetRequest.objects.create(
        unit=unit,
        description=description,
        justification=justification,
        status = AssetRequest.UNDER_COES_REVIEW
    )

    audit_log(
        target=asset_request,
        action="create",
        note=f"Solicitud de activo creada para la unidad {unit.name}.",
        actor=user,
    )

    return asset_request


def update_asset_request(
    *,
    ar_id: int,
    description: str | None = None,
    justification: str | None = None,
    user,
    ):
    ar = AssetRequest.objects.get(id=ar_id)
    if ar.status != AssetRequest.REQUEST_CHANGES:
        raise ValidationError("Solo se pueden editar solicitudes en estado Borrador o Cambios Solicitados.")

    check_ar_fields_not_empty(
        description=description or "",
        justification=justification or "",
    ) 
    

    ar.description = description
    ar.justification = justification
    ar.updated_at = timezone.now()
    ar.status = AssetRequest.UNDER_COES_REVIEW
    ar.save()



    audit_log(
        target=ar,
        action="update",
        note=f"Solicitud de activo actualizada. Nueva descripción: {description}, Nueva justificación: {justification}",
        actor=user,
    )

    return ar


def apply_review_action(
        *,
        user,
        ar: AssetRequest,
        permission,
        action: str,
        reviewer_note=""):
    
    action = action.strip()
    

    if action == "approve":
        ar.status = AssetRequest.UNDER_SF_REVIEW
        ar.save()

        audit_log(
            target=ar,
            action="approve",
            note=f"Solicitud de activo aprobada. Nota del revisor: {reviewer_note}",
            actor=user,
        )

        return True, None
    
    if action == "request_changes":
        return _handle_request_changes_action(ar=ar, user=user, permission=permission, reviewer_note=reviewer_note)
    
    if action == "reject":
        return _handle_reject_action(ar=ar, user=user, permission=permission, reviewer_note=reviewer_note)
        




@transaction.atomic
def request_changes(*, ar: AssetRequest, user, note: str, permission: str):
    note = (note or "").strip()
    if not note:
        raise ValidationError("Debe indicar una nota para solicitar cambios.")

    prefix = "COES" if permission == SpecialMembership.CONTROLLER_REVIEWER else "Finanzas"
    
    audit_log(
        target=ar,
        action="request_changes",
        note=f"Cambios solicitados por {prefix}: {note}",
        actor=user
    )
    ar.status = AssetRequest.REQUEST_CHANGES
    ar.updated_at = timezone.now()
    ar.save(update_fields=["status", "updated_at"])



def _handle_request_changes_action(*, ar, user, permission, reviewer_note):
    if permission in (SpecialMembership.CONTROLLER_REVIEWER, SpecialMembership.FINANCES_REVIEWER, SpecialMembership.FINANCES_SIGNER) and ar.status in (AssetRequest.UNDER_COES_REVIEW, AssetRequest.UNDER_SF_REVIEW):
        if not (reviewer_note or "").strip():
            return False, "Debe indicar una nota para solicitar cambios."
        request_changes(ar=ar, user=user, note=reviewer_note, permission=permission)
        return True, None
    return False, None


def _handle_reject_action(*, ar, user, permission, reviewer_note):
    if permission in (SpecialMembership.CONTROLLER_REVIEWER, SpecialMembership.FINANCES_REVIEWER, SpecialMembership.FINANCES_SIGNER) and ar.status in (AssetRequest.UNDER_COES_REVIEW, AssetRequest.UNDER_SF_REVIEW):
        
        if not (reviewer_note or "").strip():
            return False, "Debe indicar el motivo del rechazo."
        
        ar.status = AssetRequest.REJECTED
        ar.updated_at = timezone.now()
        ar.save(update_fields=["status", "updated_at"])

      

        prefix = "COES" if permission == SpecialMembership.CONTROLLER_REVIEWER else "Finanzas"
        audit_log(
            target=ar,
            action="reject",
            note=f"Solicitud de activo rechazada por {prefix}. Nota del revisor: {reviewer_note}",
            actor=user,
        )
        return True, None
    
    return False, None



def get_review_mode(
    *,
    user,
    active_unit,
    ar: AssetRequest,
) -> str:
    if ar.status == AssetRequest.UNDER_SF_REVIEW and user_is_finances(user, active_unit):
        return "finances"
    elif ar.status == AssetRequest.UNDER_COES_REVIEW and user_is_controller(user, active_unit):
        return "coes"
    else:
        raise ValidationError("No tiene permiso para revisar esta solicitud.")
    

@transaction.atomic
def accept_line(
        *,
        line: AssetRequestLine,
        user,
        executing_unit,
):
    if line.status != AssetRequestLine.SEND_TO_UNIT:
        raise ValidationError("Solo se pueden aceptar líneas que estén en estado 'Enviar a unidad'.")
        

    create_economic_movement(executing_unit=executing_unit, 
        kind=EconomicMovement.RESERVATION,
        amount=-line.quantity * line.unit_cost,
        budget_category=EconomicMovement.ASSETS,
        description=f"Reserva para línea de solicitud de activo '{line.annual_asset.name}' ({line.quantity} unidad(es) a un precio unitario estimado de {line.unit_cost}).",
        target=line,
    )

    line.status = AssetRequestLine.IN_PROCUREMENT
    line.save(update_fields=["status", "updated_at"])

    

    audit_log(
        target=line.request,
        action="accept_line",
        note=f"Línea de solicitud de activo aceptada para compra. Reserva creada para {line.quantity} unidad(es) de '{line.annual_asset.name}' a un precio unitario estimado de {line.unit_cost}.",
        actor=user,
    )


def check_all_lines_reviewed(ar: AssetRequest) -> bool:
    if not ar.lines.filter(status=AssetRequestLine.SEND_TO_UNIT).exists():
        ar.status = AssetRequest.COMPLETED
        ar.save(update_fields=["status", "updated_at"])
        audit_log(
            target=ar,
            action="complete_request",
            note="Todas las líneas de la solicitud han sido revisadas. Solicitud marcada como COMPLETADA.",
            actor=None,
        )
        return True
    

def reject_line(
        *,
        line: AssetRequestLine,
        user,
        executing_unit,
):
    if line.status != AssetRequestLine.SEND_TO_UNIT:
        raise ValidationError("Solo se pueden rechazar líneas que estén en estado 'Enviar a unidad'.")

    line.status = AssetRequestLine.REJECTED
    line.save(update_fields=["status", "updated_at"])

    audit_log(
        target=line.request,
        action="reject_line",
        note=f"Línea de solicitud de activo '{line.annual_asset.name}' rechazada para compra.",
        actor=user,
    )


@transaction.atomic
def mark_asset_as_delivered(*,
    asset: AnnualAsset,
    user):
    
    asset.status = AnnualAsset.DELIVERED
    asset.save(update_fields=["status", "updated_at"])
    ##Enviar correo al solicitante notificando que la línea ha sido marcada como entregada (opcional)




@transaction.atomic
def set_lines_final_cost(*, 
    annual_asset: AnnualAsset,
    final_unit_price: Decimal,
):
    lines = AssetRequestLine.objects.filter(annual_asset=annual_asset, status=AssetRequestLine.IN_PROCUREMENT)
    for line in lines:

        create_economic_movement(
            executing_unit=line.request.unit,
            kind=EconomicMovement.RESERVATION,
            amount = line.quantity * line.unit_cost,  # Liberar la reserva anterior
            budget_category=EconomicMovement.ASSETS,
            description=f"Reversión de reserva para línea de solicitud de activo '{line.annual_asset.name}' debido a actualización de precio final."
        )

        create_economic_movement(
            executing_unit=line.request.unit,
            kind=EconomicMovement.EXECUTED,
            amount=-line.quantity * final_unit_price,  # Crear nueva reserva con el precio final
            budget_category=EconomicMovement.ASSETS,
            description=f"Reserva final para línea de solicitud de activo '{line.annual_asset.name}' con precio final asignado ({final_unit_price} por unidad)."
        )


        audit_log(
            target=line.request,
            action="update_line_cost",
            note=f"Precio unitario actualizado para línea de solicitud de activo '{line.annual_asset.name}'. Nuevo precio unitario: {final_unit_price}.",
            actor=None,
        )

        