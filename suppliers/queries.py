


from datetime import date

from django.shortcuts import get_object_or_404
from audit.models import AuditLog
from suppliers.models import Supplier, SupplierChangeRequest
from django.db.models import Q
from django.db.models.query import QuerySet


def get_active_suppliers_queryset(
    *,
    province: str | None = None,
    search: str | None = None,
    category_id: int | None = None,
    created_range: tuple[date, date] | None = None, # (inicio, fin)
    updated_range: tuple[date, date] | None = None, # (inicio, fin)
) -> QuerySet[Supplier]:

    qs = Supplier.objects.filter(is_active=True).order_by("legal_name")

    province = (province or "").strip()
    if province:
        qs = qs.filter(province=province)

    if search:
        qs = qs.filter(
            Q(legal_name__icontains=search) |
            Q(trade_name__icontains=search) |
            Q(id_number__icontains=search)
        )
    
    if category_id:
        qs = qs.filter(categories__id=category_id).distinct()

    # Filtrado por rango de creación
    if created_range:
        start_date, end_date = created_range
        qs = qs.filter(created_at__date__range=(start_date, end_date))

    # Filtrado por rango de actualización
    if updated_range:
        start_date, end_date = updated_range
        qs = qs.filter(updated_at__date__range=(start_date, end_date))
    
    return qs



def get_supplier(*, supplier_id: int):
    return get_object_or_404(Supplier, id=supplier_id, is_active=True)


def get_supplier_change_requests_queryset(
    *,
    supplier_id: int | None = None,
    search: str | None = None,
    status: str | None = None,
) -> QuerySet:

    qs = SupplierChangeRequest.objects.select_related("draft", "executing_unit").all().order_by("created_at")

    if status is not None:
        qs = qs.filter(status=status)

    if supplier_id is not None:
        qs = qs.filter(draft__supplier__id=supplier_id)

    if search:
        qs = qs.filter(
            Q(draft__legal_name__icontains=search) |
            Q(draft__trade_name__icontains=search) |
            Q(draft__id_number__icontains=search)
        )

    return qs



def get_supplier_change_request_logs_queryset(
    *,
    change_request_id: int,
) -> QuerySet[AuditLog]:

    return AuditLog.objects.filter(
        target_app="suppliers",
        target_model=SupplierChangeRequest._meta.model_name,
        target_id=change_request_id,
    ).order_by("-created_at")


def get_supplier_change_request(*,
    req_id: int):
    return get_object_or_404(SupplierChangeRequest, id=req_id)