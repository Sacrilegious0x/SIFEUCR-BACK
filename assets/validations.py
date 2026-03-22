
from django.forms import ValidationError
from core.models import SpecialMembership
from service_purchases.services import ERR_NOT_AUTHORIZED


def can_review_assets(*, user, executing_unit):
    return SpecialMembership.objects.filter(
        Membership__user=user,
        Membership__executing_unit=executing_unit,
        Membership__is_active=True,
        permission__in=(
            SpecialMembership.FINANCES_REVIEWER,
            SpecialMembership.FINANCES_SIGNER,
            SpecialMembership.CONTROLLER_REVIEWER,
        ),
    ).exists()
    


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
    )
    if permission not in valid_permissions:
        raise ValidationError(ERR_NOT_AUTHORIZED)
    return permission



def is_active_unit_ar_unit(*, ar_id: int, active_unit_id: int) -> bool:
    from .queries import get_request_by_id

    ar = get_request_by_id(ar_id)
    return ar.unit_id == active_unit_id



def check_ar_fields_not_empty(
    *,
    description: str,
    justification: str,
):
    description = description.strip()
    if not description:
        raise ValidationError("La descripción no puede estar vacía.")
    
    justification = justification.strip() 
    if not justification:
        raise ValidationError("La justificación no puede estar vacía.")