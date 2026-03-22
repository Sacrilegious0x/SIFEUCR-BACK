from typing import Any

from .models import AuditLog


def audit_log(*, actor, target, action: str, note: str = "") -> AuditLog:
    """
    Registra una acción del usuario sobre un objeto del sistema.

    - actor: request.user (o None si algún día lo ocupás)
    - target: instancia de modelo (debe tener pk y _meta)
    - action: string tipo "PURCHASE_APPROVED"
    - note: texto opcional
    """
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target_app=target._meta.app_label,
        target_model=target._meta.model_name,
        target_id=getattr(target, "pk", None),
        note=note,
    )
