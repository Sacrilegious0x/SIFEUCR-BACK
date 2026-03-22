
from core.models import ExecutingUnit
from django.core.exceptions import PermissionDenied


def get_user_units(user):
    """Retrieve the list of executing units the user is a member of."""
    return ExecutingUnit.objects.filter(
        memberships__user=user,
        memberships__is_active=True,
        is_active=True,
    ).distinct().order_by("name")


def check_user_is_member(unit_id, user):
    if not ExecutingUnit.objects.filter(
        id=unit_id,
        memberships__user=user,
        memberships__is_active=True,
        is_active=True,
    ).exists():
        raise PermissionDenied("El usuario no es miembro de la unidad ejecutora seleccionada.") 
    