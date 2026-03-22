
from django.db.models import Q, QuerySet
from datetime import date
from assets.models import AssetRequest, AnnualAsset, AssetRequestLine
from audit.models import AuditLog
from django.db.models.functions import Coalesce
from django.db.models import Sum



def get_asset_requests_queryset(
    executing_unit_id: int | None = None,
    statuses: list[str] | None = None,
    search: str | None = None,
    created_range: tuple[date, date] | None = None,
    updated_range: tuple[date, date] | None = None,
    ) -> QuerySet[AssetRequest]:
    
    qs = AssetRequest.objects.all().order_by("-updated_at")

    if executing_unit_id is not None:
        qs = qs.filter(unit_id=executing_unit_id)

    if statuses:
        qs = qs.filter(status__in=statuses)

    if search:
        qs = qs.filter(
            Q(description__icontains=search))
        
    if created_range:
        start_date, end_date = created_range
        qs = qs.filter(created_at__date__range=(start_date, end_date))

    if updated_range:
        start_date, end_date = updated_range
        qs = qs.filter(updated_at__date__range=(start_date, end_date))


    return qs




def get_unit_asset_requests_queryset(
    executing_unit_id: int,
    **kwargs
    ) -> QuerySet[AssetRequest]:
    return get_asset_requests_queryset(executing_unit_id=executing_unit_id, **kwargs)   



def get_global_asset_requests_queryset(
    **kwargs
    ) -> QuerySet[AssetRequest]:
    return get_asset_requests_queryset(**kwargs)
    
    
def get_request_by_id(request_id: int) -> AssetRequest:
    return AssetRequest.objects.get(id=request_id)


def get_asset_request_logs(request_id: int) -> QuerySet:
    return AuditLog.objects.filter(
        target_app=AssetRequest._meta.app_label,
        target_model=AssetRequest._meta.model_name,
        target_id=request_id
    ).order_by("-created_at")
 


def get_annual_assets():
    return AnnualAsset.objects.filter(is_active=True ).order_by("name")



def get_annual_asset_total_units(*, annual_asset_id: int) -> int:
    result = AssetRequestLine.objects.filter(annual_asset_id=annual_asset_id).aggregate(
        total=Coalesce(
            Sum("quantity"),
            0,
        )
    )
    return result["total"]