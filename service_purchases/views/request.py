# Django imports
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status

# Core App imports
from core.models import Category
from core.queries import get_categories_queryset
from core.services import ActiveUnitMixin, get_active_executing_unit
from core.utils import parse_date_range

# Suppliers App imports
from service_purchases.serializers import (
    NewServiceRequestSerializer,
    ServicePurchaseRequestDetailsSerializer,
    EditServiceRequestSerializer,
    ServicePurchaseRequestListSerializer,
)
from core.serializers import AuditLogSerializer
from suppliers.models import Supplier
from suppliers.services_hacienda import (
    fetch_hacienda_payload, 
    hacienda_situation_summary, 
    hacienda_allows_purchase
)

# Service Purchases App imports
from service_purchases.models import ServicePurchaseRequest
from service_purchases.permissions import IsActiveUnitSPRUnit, IsActiveUnitSPRUnitOrReviewer, is_active_unit_spr_unit
from service_purchases.queries import (
    get_service_requests_for_unit, 
    get_service_request, 
    get_purchase_request_logs
)
from service_purchases.services import (
    is_spr_draft_or_request_changes,
    create_spr_draft,
    submit_request,
    update_spr # Importado correctamente como servicio
)
from suppliers.services_hacienda import HaciendaError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

# Constantes
UNIT_REQUESTS_URL = "service_purchases:unit_requests"


from rest_framework.generics import ListAPIView


# ---------------------------------------------------------
# 1. FLUJO DE CREACIÓN (Selección y Detalles)
# ---------------------------------------------------------




# ---------------------------------------------------------
# 2. GESTIÓN DE SOLICITUD (Draft, Confirmar, Editar)
# ---------------------------------------------------------

class NewServiceRequestView(ActiveUnitMixin, APIView,):
    permission_classes = [IsAuthenticated]

    def get(self, request, supplier_id: int, *args, **kwargs):
        supplier = get_object_or_404(Supplier, id=supplier_id, is_active=True)

        unit = self.active_unit

        categories = Category.objects.filter(is_active=True).order_by("name")

        return Response(
            {
                "supplier": {
                    "id": supplier.id,
                    "legal_name": supplier.legal_name,
                    "trade_name": supplier.trade_name,
                    "id_number": supplier.id_number,
                },
                "active_unit": {
                    "id": unit.id,
                    "name": unit.name,
                },
                "categories": [
                    {"id": c.id, "name": c.name}
                    for c in categories
                ],
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request, supplier_id: int, *args, **kwargs):
        supplier = get_object_or_404(Supplier, id=supplier_id, is_active=True)

        unit = self.get_unit_or_raise()

        serializer = NewServiceRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        try:
            spr = create_spr_draft(
                user=request.user,
                unit=unit,
                supplier_id=supplier.id,
                category_id=data["category_id"],
                description=data["description"].strip(),
                justification=data["justification"].strip(),
                subtotal=data["subtotal"],
            )
        except HaciendaError as e:
            status_code = status.HTTP_400_BAD_REQUEST
            if getattr(e, "status_code", None) is None:
                status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return Response({"detail": f"Hacienda: {str(e)}"}, status=status_code)
        except ValidationError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "ok": True,
                "service_request_id": spr.pk,
                "detail": "Borrador de solicitud creado exitosamente.",
                "request_status": spr.get_status_display(),
            },
            status=status.HTTP_201_CREATED,
        )


class ServicePurchaseRequestDetailView(ActiveUnitMixin, APIView):
    permission_classes = [IsAuthenticated, IsActiveUnitSPRUnitOrReviewer]

    def get(self, request, request_id: int):
        self.get_unit_or_raise()
        spr = get_service_request(spr_id=request_id)
       
        self.check_object_permissions(request, spr)
        data = ServicePurchaseRequestDetailsSerializer(spr).data

        logs_qs = get_purchase_request_logs(spr)
        logs_data = AuditLogSerializer(logs_qs, many=True).data

        response_data = dict(data)
        response_data["payload"] = fetch_hacienda_payload(spr.supplier.id_number)
        response_data["logs"] = logs_data

        return Response(response_data)



class ConfirmServiceRequestView(ActiveUnitMixin, APIView):
    permission_classes = [IsAuthenticated, IsActiveUnitSPRUnit]



    def post(self, request, request_id: int):
        spr = get_service_request(spr_id=request_id)
        self.get_unit_or_raise()

        self.check_object_permissions(request, spr)

        if not is_spr_draft_or_request_changes(spr_id=spr.id):
            return Response(
                {"detail": "La solicitud no está en un estado válido para envío."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        action = (request.data.get("action") or "").strip()

        if action != "submit":
            return Response(
                {"detail": "Acción inválida."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            submit_request(spr, request.user)
        except Exception as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "ok": True,
                "detail": "Solicitud enviada a revisión correctamente.",
            },
            status=status.HTTP_200_OK,
        )



class EditServiceRequestView(ActiveUnitMixin, APIView):
    permission_classes = [IsAuthenticated, IsActiveUnitSPRUnit]

    def get(self, request, request_id: int):
        spr = get_service_request(spr_id=request_id)
        self.get_unit_or_raise()
        self.check_object_permissions(request, spr)

        if not is_spr_draft_or_request_changes(spr_id=spr.id):
            return Response(
                {"detail": "La solicitud no se puede editar en su estado actual."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response(
            {
                "request": ServicePurchaseRequestDetailsSerializer(spr).data,
                "categories": [
                    {"id": c.id, "name": c.name}
                    for c in get_categories_queryset()
                ],
            },
            status=status.HTTP_200_OK,
        )
    

    def patch(self, request, request_id: int):
        spr = get_service_request(spr_id=request_id)
        self.get_unit_or_raise()
        self.check_object_permissions(request, spr)

        if not is_spr_draft_or_request_changes(spr_id=spr.id):
            return Response(
                {"detail": "La solicitud no se puede editar en su estado actual."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = EditServiceRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            spr = update_spr(
                user=request.user,
                spr=spr,
                category_id=data["category_id"],
                description=data["description"],
                justification=data["justification"],
                subtotal=data["subtotal"],
            )
        except ValidationError as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "ok": True,
                "detail": "Solicitud actualizada correctamente.",
                "request": ServicePurchaseRequestDetailsSerializer(spr).data,
            },
            status=status.HTTP_200_OK,
        )





# ---------------------------------------------------------
# 3. CONSULTA Y LISTADOS (Vistas e Historial)
# ---------------------------------------------------------


class UnitServiceRequestsView(ActiveUnitMixin, ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ServicePurchaseRequestListSerializer

    def get_queryset(self):
        unit = self.get_unit_or_raise()

        status_filter = (self.request.query_params.get("status") or "").strip().lower()
        search_query = (self.request.query_params.get("q") or "").strip()

        created_range = parse_date_range(
            self.request.query_params.get("start_created"),
            self.request.query_params.get("end_created"),
        )
        updated_range = parse_date_range(
            self.request.query_params.get("start_updated"),
            self.request.query_params.get("end_updated"),
        )

        self._created_range_invalid = (
            (self.request.query_params.get("start_created") or self.request.query_params.get("end_created"))
            and not created_range
        )
        self._updated_range_invalid = (
            (self.request.query_params.get("start_updated") or self.request.query_params.get("end_updated"))
            and not updated_range
        )

        return get_service_requests_for_unit(
            executing_unit_id=unit.id,
            statuses=None if not status_filter else [status_filter.upper()],
            search=search_query or None,
            created_range=created_range,
            updated_range=updated_range,
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)

        unit = self.get_unit_or_raise()

        meta = {
            "unit": {
                "id": unit.id,
                "name": unit.name,
            },
            "filters": {
                "status": (request.query_params.get("status") or "").strip().lower(),
                "q": (request.query_params.get("q") or "").strip(),
                "start_created": request.query_params.get("start_created"),
                "end_created": request.query_params.get("end_created"),
                "start_updated": request.query_params.get("start_updated"),
                "end_updated": request.query_params.get("end_updated"),
            },
            "warnings": [],
        }

        if getattr(self, "_created_range_invalid", False):
            meta["warnings"].append("Rango de creación inválido.")
        if getattr(self, "_updated_range_invalid", False):
            meta["warnings"].append("Rango de actualización inválido.")

        response.data = {
            "meta": meta,
            **response.data,
        }
        return response

class RequestPaymentView(ActiveUnitMixin, APIView):
    permission_classes = [IsAuthenticated, IsActiveUnitSPRUnit]

    def post(self, request, request_id: int):
        spr = get_service_request(spr_id=request_id)

        self.check_object_permissions(request, spr)

        if spr.status != ServicePurchaseRequest.APPROVED:
            return Response(
                {"detail": "No puede solicitar el pago de la solicitud en su estado actual."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        spr.request_payment(user=request.user)

        return Response(
            {
                "ok": True,
                "detail": "Pago solicitado exitosamente.",
            },
            status=status.HTTP_200_OK,
        )