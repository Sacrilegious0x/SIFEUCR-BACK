from core.models import SpecialMembership
from rest_framework import permissions
from core.services import get_active_executing_unit




def can_review_services_purchases(user, active_unit) -> bool:
    return SpecialMembership.objects.filter(
        Membership__user=user,
        Membership__executing_unit=active_unit,
        Membership__is_active=True,
    ).exists()


def can_review_supplier_requests(user, active_unit) -> bool:
    return SpecialMembership.objects.filter(
        Membership__user=user,
        Membership__executing_unit=active_unit,
        Membership__is_active=True,
        permission__in=(
            SpecialMembership.FINANCES_REVIEWER,
            SpecialMembership.FINANCES_SIGNER,
        ),
    ).exists()


def can_view_global_history(user, active_unit) -> bool:
    return can_review_services_purchases(user, active_unit)


def user_is_finances(user, active_unit) -> bool:
    return SpecialMembership.objects.filter(
        Membership__user=user,
        Membership__executing_unit=active_unit,
        Membership__is_active=True,
        permission__in=(
            SpecialMembership.FINANCES_REVIEWER,
            SpecialMembership.FINANCES_SIGNER,
        ),
    ).exists()


def user_is_controller(user, active_unit) -> bool:
    return SpecialMembership.objects.filter(
        Membership__user=user,
        Membership__executing_unit=active_unit,
        Membership__is_active=True,
        permission=SpecialMembership.CONTROLLER_REVIEWER,
    ).exists()




class IsFinancesUser(permissions.BasePermission):
    """Permiso para usuarios con rol de finanzas en la unidad activa."""
    def has_permission(self, request, view):
        try:
            unit = get_active_executing_unit(request)
            return user_is_finances(request.user, unit)
        except Exception:
            return False
        

