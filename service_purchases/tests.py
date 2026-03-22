from django.core.exceptions import PermissionDenied
from django.utils import timezone

from service_purchases.models import SignatureAuthority, PurchaseSignature




def _require_signature_authority(user, role: str):
    auth = SignatureAuthority.objects.filter(user=user, is_active=True).first()
    if not auth or auth.role != role:
        raise PermissionDenied("No estás autorizado para firmar este tipo de orden.")
    return auth



def sign_purchase(request_obj, user, role: str):
    """
    Marca la firma del rol (FINANCES o PRESIDENCY) como firmada.
    """
    _require_signature_authority(user, role)

    sig, _ = PurchaseSignature.objects.get_or_create(
        request=request_obj,
        role=role,
        defaults={"status": PurchaseSignature.PENDING},
    )

    if sig.status == PurchaseSignature.SIGNED:
        return sig

    sig.status = PurchaseSignature.SIGNED
    sig.signed_by = user
    sig.signed_at = timezone.now()
    sig.save(update_fields=["status", "signed_by", "signed_at"])
    return sig