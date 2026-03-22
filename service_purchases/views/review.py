from django.contrib.auth.decorators import login_required
from django.db.models import Case, IntegerField, When
from django.shortcuts import get_object_or_404, redirect, render
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.response import Response

from core.models import SpecialMembership
from core.permissions import can_view_global_history
from core.queries import get_excecuting_units_queryset
from core.utils import parse_date_range
from core.services import get_active_executing_unit
from service_purchases.models import ServicePurchaseRequest
from suppliers.services_hacienda import fetch_hacienda_payload, hacienda_allows_purchase, hacienda_situation_summary

from service_purchases.services import (
    apply_review_action,
    can_edit_purchase_order_number,
    get_review_permission,
)

from service_purchases.queries import get_service_requests_global, review_inbox_queryset

from rest_framework.permissions import IsAuthenticated
from rest_framework.generics import ListAPIView
from service_purchases.serializers import ReviewServiceRequestActionSerializer, ServicePurchaseRequestListSerializer
from core.services import ActiveUnitMixin
from service_purchases.permissions import CanReviewServicesPurchases
from rest_framework.views import APIView

class ServicePurchaseReviewInboxView(ActiveUnitMixin, ListAPIView):
    permission_classes = [IsAuthenticated, CanReviewServicesPurchases]
    serializer_class = ServicePurchaseRequestListSerializer

    def get_queryset(self):
        active_unit = self.active_unit

        try:
            permission = get_review_permission(
                user=self.request.user,
                active_unit=active_unit,
            )
        except ValidationError as exc:
            raise PermissionDenied(str(exc)) from exc

        self.review_permission = permission

        qs = review_inbox_queryset(permission=permission)

        if permission == SpecialMembership.FINANCES_SIGNER:
            qs = qs.annotate(
                sort_key=Case(
                    When(
                        status__in=[
                            ServicePurchaseRequest.AWAITING_SF_SIGNATURE,
                            ServicePurchaseRequest.PAYMENT_REQUESTED,
                        ],
                        then=1,
                    ),
                    default=2,
                    output_field=IntegerField(),
                )
            ).order_by("sort_key", "-created_at")
        else:
            qs = qs.order_by("-created_at")

        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)

        response.data = {
            "active_unit": {
                "id": self.active_unit.id,
                "name": self.active_unit.name,
            },
            "review_permission": getattr(self, "review_permission", None),
            **response.data,
        }
        return response




class ReviewServiceRequestView(ActiveUnitMixin, APIView):
    permission_classes = [IsAuthenticated, CanReviewServicesPurchases]

    def post(self, request, request_id: int):
        spr = get_object_or_404(
            ServicePurchaseRequest.objects.select_related(
                "executing_unit", "supplier", "category"
            ),
            id=request_id,
        )

        try:
            permission = get_review_permission(
                user=request.user,
                active_unit=self.active_unit,
            )
        except ValidationError as exc:
            raise PermissionDenied(str(exc)) from exc

        serializer = ReviewServiceRequestActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            _, action_error = apply_review_action(
                spr=spr,
                user=request.user,
                permission=permission,
                action=serializer.validated_data["action"],
                purchase_order_number=serializer.validated_data.get("purchase_order_number", ""),
                reviewer_note=serializer.validated_data.get("reviewer_note", ""),
            )

            if action_error:
                return Response(
                    {"detail": action_error},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            return Response(
                {
                    "ok": True,
                    "detail": "Acción aplicada correctamente.",
                },
                status=status.HTTP_200_OK,
            )

        except Exception as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )









def global_history(request):
    """
    Vista de historial global de solicitudes de compra de servicios con filtros.
    """
    active_unit = get_active_executing_unit(request)
    
    # 1. Validar permisos
    try:
        if not can_view_global_history(request.user, active_unit):
            raise PermissionDenied("No tenés permiso para ver el historial global.")
    except ValidationError as exc:
        raise PermissionDenied(str(exc)) from exc

    # 2. Capturar parámetros del formulario
    q = request.GET.get("q", "").strip()
    unit_id = request.GET.get("unit_id", "").strip()
    
    # Capturar fechas usando tu función de utilidad
    created_range = parse_date_range(
        request.GET.get("start_created"), 
        request.GET.get("end_created")
    )

    # 3. Construir diccionario de filtros dinámicos (kwargs)
    search_filters = {
        "search": q,
        "created_range": created_range,
        "statuses": [ServicePurchaseRequest.APPROVED, ServicePurchaseRequest.PAYMENT_REQUESTED, ServicePurchaseRequest.PAYMENT_PROCESSED],
    }

    # Solo filtramos por unidad si se seleccionó una específica
    if unit_id and unit_id.isdigit():
        search_filters["executing_unit_id"] = int(unit_id)

    # 4. Obtener el QuerySet usando el desempaquetado de filtros
    qs = get_service_requests_global(**search_filters).order_by("-updated_at")

    # 5. Datos para el contexto
    units = get_excecuting_units_queryset() # Para el selector en el HTML
    
    return render(request, "service_purchases/review/global_history.html", {
        "active_unit": active_unit,
        "units": units,
        "rows": qs, # Pasamos el qs directamente, es más eficiente
        "query": q,
        "selected_unit": int(unit_id) if unit_id.isdigit() else None,
        "start_created": request.GET.get("start_created"),
        "end_created": request.GET.get("end_created"),
    })