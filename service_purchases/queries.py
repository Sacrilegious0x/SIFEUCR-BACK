from datetime import date
from django.forms import ValidationError
from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404

from audit.models import AuditLog
from core.models import SpecialMembership
from service_purchases.models import ServicePurchaseRequest
from service_purchases.services import ERR_NOT_AUTHORIZED

def _get_service_request_queryset(
    *,
    executing_unit_id: int | None = None,
    statuses: list[str] | None = None,
    search: str | None = None,
    created_range: tuple[date, date] | None = None,
    updated_range: tuple[date, date] | None = None,
) -> QuerySet[ServicePurchaseRequest]:

    qs = ServicePurchaseRequest.objects.all().order_by("-updated_at")

    if executing_unit_id is not None:
        qs = qs.filter(executing_unit__id=executing_unit_id)
    
    if statuses:
        qs = qs.filter(status__in=statuses)
    
    if search:
        # Nota: Asegúrate de que legal_name sea el campo correcto en tu modelo Supplier
        qs = qs.filter(
            Q(purchase_order_number__icontains=search) | # Corregido de order_number a purchase_order_number
            Q(supplier__legal_name__icontains=search) |
            Q(supplier__trade_name__icontains=search) |
            Q(supplier__id_number__icontains=search)
        )

    if created_range:
        start_date, end_date = created_range
        qs = qs.filter(created_at__date__range=(start_date, end_date))

    if updated_range:
        start_date, end_date = updated_range
        qs = qs.filter(updated_at__date__range=(start_date, end_date))
    
    return qs

# --- Consultas Públicas ---

def get_service_request(*, spr_id: int) -> ServicePurchaseRequest:
    return get_object_or_404(ServicePurchaseRequest, id=spr_id)

def get_service_requests_for_unit(*, executing_unit_id: int, **kwargs):
    return _get_service_request_queryset(executing_unit_id=executing_unit_id, **kwargs).order_by("-created_at")


def get_service_requests_global(**kwargs):
    return _get_service_request_queryset(**kwargs)


def review_inbox_queryset(*, permission: str, **kwargs):
    """
    Bandeja de entrada para revisores. 
    Permite filtrar los resultados de la bandeja usando los mismos parámetros (search, dates).
    """
    statuses = []
    if permission == SpecialMembership.CONTROLLER_REVIEWER:
        statuses = [ServicePurchaseRequest.UNDER_COES_REVIEW]
    elif permission == SpecialMembership.FINANCES_REVIEWER:
        statuses = [ServicePurchaseRequest.UNDER_SF_REVIEW]
    elif permission == SpecialMembership.FINANCES_SIGNER:
        statuses = [
            ServicePurchaseRequest.AWAITING_SF_SIGNATURE,
            ServicePurchaseRequest.UNDER_SF_REVIEW,
            ServicePurchaseRequest.PAYMENT_REQUESTED
        ]
    elif permission == SpecialMembership.PRESIDENCY_SIGNER:
        statuses = [ServicePurchaseRequest.AWAITING_PRESIDENT_SIGNATURE]
    else:
        raise ValidationError(ERR_NOT_AUTHORIZED)

    return _get_service_request_queryset(statuses=statuses, **kwargs)


def get_purchase_request_logs(spr: ServicePurchaseRequest | int) -> QuerySet[AuditLog]:
    spr_id = spr if isinstance(spr, int) else spr.pk
    return AuditLog.objects.filter(
        target_app=ServicePurchaseRequest._meta.app_label,
        target_model=ServicePurchaseRequest._meta.model_name, # Suele ser 'servicepurchaserequest'
        target_id=spr_id,
    ).order_by("-created_at")