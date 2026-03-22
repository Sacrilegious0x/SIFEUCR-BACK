from django.forms import ValidationError
from rest_framework.permissions import BasePermission
from core.models import SpecialMembership
from core.services import NoActiveUnit, get_active_executing_unit

from service_purchases.models import ServicePurchaseRequest


class IsActiveUnitSPRUnit(BasePermission):
    message = "No tenés acceso a esta solicitud."

    def has_permission(self, request, view):
        # Object-level permission will do the real check.
        return True

    def has_object_permission(self, request, view, obj):
        active_unit_id = get_active_executing_unit(request).id
        if not active_unit_id:
            return False

        try:
            active_unit_id = int(active_unit_id)
        except Exception:
            return False

        executing_unit_id = getattr(obj, "executing_unit_id", None)
        if executing_unit_id is None and getattr(obj, "executing_unit", None) is not None:
            executing_unit_id = getattr(obj.executing_unit, "id", None)

        return executing_unit_id == active_unit_id


def is_active_unit_spr_unit(*,
        spr_id: int,
        active_unit_id
        ) -> bool:
    return ServicePurchaseRequest.objects.filter(
        pk=spr_id,
        executing_unit__id=active_unit_id,
    ).exists() 



class IsActiveUnitSPRUnitOrReviewer(BasePermission):
    message = "No tenés acceso a esta solicitud."

    def has_permission(self, request, view):
        # Object-level permission will do the real check.
        return True

    def has_object_permission(self, request, view, obj):
        unit = get_active_executing_unit(request)
        if not unit:
            return False

        if is_active_unit_spr_unit(spr_id=obj.id, active_unit_id=unit.id):
            return True
        elif _can_review_services_purchases(user= request.user, active_unit= unit):
            return True
    



def _can_review_services_purchases(*, user, active_unit) -> str:
    try:
        special_membership = SpecialMembership.objects.get(
            Membership__user=user,
            Membership__executing_unit=active_unit,
            Membership__is_active=True,
        )
    except SpecialMembership.DoesNotExist as exc:
        return False

    permission = special_membership.permission
    valid_permissions = (
        SpecialMembership.CONTROLLER_REVIEWER,
        SpecialMembership.FINANCES_REVIEWER,
        SpecialMembership.FINANCES_SIGNER,
        SpecialMembership.PRESIDENCY_SIGNER,
    )
    if permission in valid_permissions:
        return True
    return False


class CanReviewServicesPurchases(BasePermission):
    message = "No tenés permisos para revisar solicitudes de compra."

    def has_permission(self, request, view):
        try:
            unit = get_active_executing_unit(request)
        except NoActiveUnit as exc:
            # Mantener el status/detail de `NoActiveUnit` (409) cuando no hay unidad activa.
            raise exc
        except Exception:
            return False

        return _can_review_services_purchases(user=request.user, active_unit=unit)