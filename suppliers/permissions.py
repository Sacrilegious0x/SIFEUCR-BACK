from rest_framework import permissions

from core.permissions import user_is_finances
from core.services import get_active_executing_unit


class IsOwnerOrFinances(permissions.BasePermission):
    """Permite acceso al dueño de la solicitud o a finanzas en la unidad activa."""

    def has_object_permission(self, request, view, obj):
        if getattr(getattr(obj, "draft", None), "created_by_id", None) == request.user.id:
            return True

        try:
            unit = get_active_executing_unit(request)
            return user_is_finances(request.user, unit)
        except Exception:
            return False


class IsOwner(permissions.BasePermission):
    """Permiso para el usuario que creó la solicitud."""

    def has_object_permission(self, request, view, obj):
        return getattr(getattr(obj, "draft", None), "created_by_id", None) == request.user.id
