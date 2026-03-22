# suppliers/views.py

# 1. Django & Core Imports
from django.db.models import Q
from django.shortcuts import get_object_or_404

# 2. Third Party (DRF)
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

# 3. Core SIFE-UCR Imports (Mixins, Permissions, Services)
from core.models import Category
from core.queries import get_categories_queryset
from core.session import check_user_is_member
from core.serializers import AuditLogSerializer
from core.services import ActiveUnitMixin
from core.permissions import IsFinancesUser

from .permissions import IsOwner, IsOwnerOrFinances

# 4. Local App Imports (Models, Serializers, Queries, Services)
from .models import SupplierChangeRequest, Supplier, SupplierDraft
from .serializers import (
    NewSupplierRequestListSerializer, NewSupplierRequestSerializer, 
    ReviewSupplierChangeRequestSerializer, SupplierCreateRequestSerializer, 
    SupplierListSerializer, SupplierUpdateRequestSerializer
)
from .queries import (
    get_active_suppliers_queryset, get_supplier_change_request_logs_queryset, 
    get_supplier_change_requests_queryset
)
from .services import (
    approve_supplier_change_request, create_supplier_create_request, 
    create_supplier_update_request, reject_supplier_change_request, 
    request_changes_supplier_change_request, update_supplier_change_request
)
from .services_hacienda import fetch_hacienda_payload, hacienda_allows_purchase
from .services_hacienda import HaciendaError


# =============================================================================
# VISTAS DE GESTIÓN (USUARIO REGULAR)
# =============================================================================


class SupplierListView(ActiveUnitMixin, ListAPIView):
    """Listado general de proveedores activos."""
    permission_classes = [IsAuthenticated]
    serializer_class = SupplierListSerializer
    
    def get_queryset(self):
        self.get_unit_or_raise()
        params = self.request.query_params
        return get_active_suppliers_queryset(
            province=params.get("province"),
            category_id=params.get("category"),
            search=(params.get("q") or "").strip(),
        ).order_by("trade_name")


class SupplierChangeRequestListView(ActiveUnitMixin, ListAPIView):
    """Historial de solicitudes creadas por el usuario en su unidad."""
    permission_classes = [IsAuthenticated]
    serializer_class = NewSupplierRequestListSerializer
    
    def get_queryset(self):
        unit = self.get_unit_or_raise()
        q = (self.request.query_params.get("q") or "").strip()

        qs = (SupplierChangeRequest.objects
              .filter(executing_unit=unit, draft__created_by=self.request.user)
              .select_related("draft", "executing_unit")
              .order_by("-created_at"))

        if q:
            qs = qs.filter(
                Q(draft__legal_name__icontains=q) | 
                Q(draft__trade_name__icontains=q) | 
                Q(draft__id_number__icontains=q)
            )
        return qs


class NewSupplier(ActiveUnitMixin, APIView):
    """Creación de nuevas solicitudes de inscripción."""
    permission_classes = [IsAuthenticated]
    serializer_class = SupplierCreateRequestSerializer

    def get(self, request):
        unit = self.get_unit_or_raise()
        categories = Category.objects.only("id", "name").filter(is_active=True).order_by("name")
        
        return Response({
            "active_unit": {"id": unit.id, "name": unit.name},
            "categories": [{"id": c.id, "name": c.name} for c in categories],
            "provinces": SupplierDraft.PROVINCE_CHOICES,
        })

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        unit = self.get_unit_or_raise()

        # Validación Hacienda
        try:
            payload = fetch_hacienda_payload(data["id_number"])
        except HaciendaError as e:
            # 4xx from Hacienda -> treat as a user-visible validation error.
            # connectivity/timeouts -> treat as temporary outage.
            status_code = status.HTTP_400_BAD_REQUEST
            if getattr(e, "status_code", None) is None:
                status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return Response({"detail": f"Hacienda: {str(e)}"}, status=status_code)

        ok, msg = hacienda_allows_purchase(payload)
        if not ok:
            return Response({"detail": f"Hacienda: {msg}"}, status=status.HTTP_400_BAD_REQUEST)

        req = create_supplier_create_request(
            user=request.user, unit=unit, data=data, 
            category_ids=data.get("category_ids", [])
        )
        return Response({"ok": True, "change_request_id": req.pk}, status=status.HTTP_201_CREATED)


class SupplierUpdateRequestDetailsView(ActiveUnitMixin, APIView):
    """Detalle de una solicitud específica (dueño o finanzas)."""
    permission_classes = [IsAuthenticated, IsOwnerOrFinances]

    def get(self, request, request_id: int):
        req = get_object_or_404(SupplierChangeRequest, pk=request_id)
        self.get_unit_or_raise()
        self.check_object_permissions(request, req)

        logs_qs = get_supplier_change_request_logs_queryset(change_request_id=request_id)
        
        return Response({
            "request": NewSupplierRequestSerializer(req).data,
            "logs": AuditLogSerializer(logs_qs, many=True).data,
        })


class SupplierEditView(ActiveUnitMixin, APIView):
    """Solicitar actualización de datos de un proveedor existente."""
    permission_classes = [IsAuthenticated]

    def get(self, request, supplier_id: int):
        supplier = get_object_or_404(Supplier, id=supplier_id, is_active=True)
        return Response({
            "supplier": SupplierListSerializer(supplier).data,
            "categories": [{"id": c.id, "name": c.name} for c in get_categories_queryset().only("id", "name")],
            "province_choices": [{"value": v, "label": l} for v, l in SupplierDraft.PROVINCE_CHOICES],
        })

    def post(self, request, supplier_id: int):
        supplier = get_object_or_404(Supplier, id=supplier_id, is_active=True)
        unit = self.get_unit_or_raise()
        check_user_is_member(unit.id, request.user)

        serializer = SupplierUpdateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        change_request = create_supplier_update_request(
            executing_unit_id=unit.id, user=request.user,
            supplier=supplier, data=data, category_ids=data["category_ids"]
        )
        return Response({"ok": True, "change_request_id": change_request.pk}, status=status.HTTP_201_CREATED)



class EditSupplierChangeRequestView(ActiveUnitMixin, APIView):
    """Editar una solicitud que fue devuelta para corrección (CHANGES_REQUESTED)."""
    permission_classes = [IsAuthenticated, IsOwner]

    def get(self, request, request_id: int):
        req = get_object_or_404(SupplierChangeRequest, pk=request_id)
        self.get_unit_or_raise()
        self.check_object_permissions(request, req)
        if req.status != SupplierChangeRequest.CHANGES_REQUESTED:
            return Response({"detail": "No editable."}, status=status.HTTP_403_FORBIDDEN)

        supplier_payload = NewSupplierRequestSerializer(req).data
        supplier_data = supplier_payload.get("data") or {}
        supplier_data["category_ids"] = list(req.draft.categories.values_list("id", flat=True))

        return Response({
            "request": {"id": req.id, "reviewer_note": req.reviewer_note},
            "supplier": supplier_data,
            "categories": [{"id": c.id, "name": c.name} for c in Category.objects.filter(is_active=True)],
            "province_choices": [{"value": v, "label": l} for v, l in SupplierDraft.PROVINCE_CHOICES],
        })

    def patch(self, request, request_id: int):
        req = get_object_or_404(SupplierChangeRequest, pk=request_id)
        self.get_unit_or_raise()
        self.check_object_permissions(request, req)

        if req.status != SupplierChangeRequest.CHANGES_REQUESTED:
            return Response({"detail": "Estado inválido para edición."}, status=status.HTTP_403_FORBIDDEN)

        serializer_class = (
            SupplierCreateRequestSerializer
            if req.action == SupplierChangeRequest.CREATE
            else SupplierUpdateRequestSerializer
        )
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        update_supplier_change_request(
            user=request.user, change_request=req, 
            data=serializer.validated_data, category_ids=serializer.validated_data.get("category_ids", [])
        )
        return Response({"ok": True, "detail": "Solicitud actualizada."})
    

class SupplierDetailsView(ActiveUnitMixin, APIView):
    """Detalle de un proveedor aprobado (público)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, supplier_id: int):
        supplier = get_object_or_404(Supplier, id=supplier_id, is_active=True)
        data = SupplierListSerializer(supplier).data

        try:
            payload = fetch_hacienda_payload(supplier.id_number)
            data["hacienda_payload"] = payload
        except HaciendaError as e:
            # Don't fail the entire endpoint if Hacienda is down or returns an error.
            data["hacienda_payload"] = None
            data["hacienda_error"] = str(e)

        return Response(data, status=status.HTTP_200_OK)


# =============================================================================
# VISTAS DE REVISIÓN (SOLO FINANZAS)
# =============================================================================

class SupplierReviewInboxView(ActiveUnitMixin, ListAPIView):
    """Bandeja de entrada para el revisor de finanzas."""
    permission_classes = [IsAuthenticated, IsFinancesUser]
    serializer_class = NewSupplierRequestListSerializer

    def get_queryset(self):
        self.get_unit_or_raise()
        search = self.request.query_params.get("q", "").strip() or None
        return get_supplier_change_requests_queryset(search=search, status=SupplierChangeRequest.UNDER_REVIEW)


class ReviewSupplierChangeRequestView(ActiveUnitMixin, APIView):
    """Aprobar, Rechazar o Solicitar Cambios."""
    permission_classes = [IsAuthenticated, IsFinancesUser]

    def post(self, request, pk: int):
        req = get_object_or_404(SupplierChangeRequest, pk=pk)
        self.get_unit_or_raise()

        if req.status != SupplierChangeRequest.UNDER_REVIEW:
            return Response({"detail": "No está bajo revisión."}, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = ReviewSupplierChangeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action = serializer.validated_data["action"]
        reason = serializer.validated_data.get("reason", "")

        # Mapa de acciones para evitar if/else anidados
        actions = {
            ReviewSupplierChangeRequestSerializer.ACTION_APPROVE: (approve_supplier_change_request, SupplierChangeRequest.APPROVED),
            ReviewSupplierChangeRequestSerializer.ACTION_REJECT: (reject_supplier_change_request, SupplierChangeRequest.REJECTED),
            ReviewSupplierChangeRequestSerializer.ACTION_REQUEST_CHANGES: (request_changes_supplier_change_request, SupplierChangeRequest.CHANGES_REQUESTED),
        }

        func, final_status = actions.get(action)
        
        # Ejecutar función de servicio
        if action == ReviewSupplierChangeRequestSerializer.ACTION_APPROVE:
            func(user=request.user, change_request=req)
        else:
            func(user=request.user, change_request=req, reason=reason)

        return Response({"ok": True, "status": final_status})