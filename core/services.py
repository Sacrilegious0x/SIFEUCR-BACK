from dataclasses import dataclass

from django.core.exceptions import ValidationError
from core.session import get_user_units
from rest_framework.exceptions import APIException
from rest_framework import status

from .models import AnnualBudget, Membership, SpecialMembership, ExecutingUnit


class NoActiveUnit(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "No hay unidad ejecutora activa. Seleccioná una unidad primero."
    default_code = "no_active_unit"




def get_active_executing_unit(request):
    unit_id = request.session.get("active_executing_unit_id")
    units = get_user_units(request.user)

    unit = units.filter(id=unit_id, is_active=True).only("id", "name").first()

    if unit is None:
        raise NoActiveUnit()

    return unit



def get_active_executing_unit_by_id(unit_id):
    try:
        return ExecutingUnit.objects.only("id", "name").get(id=unit_id, is_active=True)
    except ExecutingUnit.DoesNotExist:
        raise NoActiveUnit()

class ActiveUnitMixin:
    active_unit = None

    def get_unit_or_raise(self):
        if getattr(self, "active_unit", None) is not None:
            return self.active_unit

        unit = get_active_executing_unit(self.request)

        if unit is None:
            from rest_framework import status
            from rest_framework.exceptions import APIException

            class NoActiveUnit(APIException):
                status_code = status.HTTP_409_CONFLICT
                default_detail = "No hay unidad ejecutora activa. Seleccioná una primero."

            raise NoActiveUnit()

        self.active_unit = unit
        return unit

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.active_unit = self.get_unit_or_raise()




############################### LOGIN ################################




@dataclass(frozen=True)
class SelectUnitResult:
    units: list[ExecutingUnit]
    error: str | None = None
    set_active_executing_unit_id: int | None = None
    redirect_to: str | None = None
    template_name: str = "core/select_unit.html"


def _is_member_of_unit(user, unit) -> bool:
    return Membership.objects.filter(user=user, executing_unit=unit, is_active=True).exists()










################################ HOME / DASHBOARD ################################


def can_review(user, active_unit) -> bool:
    return SpecialMembership.objects.filter(
        Membership__user=user,
        Membership__executing_unit=active_unit,
        Membership__is_active=True,
    ).exists()


def approval_role_for_active_unit(active_unit):
    """
    Devuelve el rol de PurchaseApproval que corresponde al hub activo.
    """
    from service_purchases.models import PurchaseApproval
    if active_unit.hub_kind == "FINANCES":
        return PurchaseApproval.FINANCES
    if active_unit.hub_kind == "CONTROLLER":
        return PurchaseApproval.CONTROLLER
    return None



