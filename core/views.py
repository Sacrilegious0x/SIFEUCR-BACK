# core/views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from assets.validations import can_review_assets
from core.queries import get_executing_unit_budget
from finances.services import get_assets_available_amount, get_services_available_amount, get_supplies_available_amount



from .permissions import (
    can_review_services_purchases,
    can_review_supplier_requests,
    can_view_global_history,
)


from rest_framework.permissions import IsAuthenticated
from core.services import ActiveUnitMixin



class DashboardView(APIView, ActiveUnitMixin):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unit = self.get_unit_or_raise()
        
        can_review_spr = can_review_services_purchases(request.user, unit)
        can_review_ssr = can_review_supplier_requests(request.user, unit)

        annual_budget = get_executing_unit_budget(unit.id)


        data = {
            "unit": {"id": unit.id, "name": unit.name},

            "permissions": {
                "can_review_purchases": bool(can_review_spr),
                "can_review_suppliers": bool(can_review_ssr),
                "can_review_assets": bool(can_review_assets(user=request.user, executing_unit=unit)),
            },

            "budget": {
                "annual": {
                    "total": annual_budget.get_anual_amount(),
                    "services": annual_budget.get_annual_services_amount(),
                    "assets": annual_budget.get_annual_assets_amount(),
                    "supplies": annual_budget.get_annual_supplies_amount(),
                },
                "semester": {
                    "services": annual_budget.get_semester_services_amount(),
                    "assets": annual_budget.get_semester_assets_amount(),
                    "supplies": annual_budget.get_semester_supplies_amount(),
                },
                "available": {
                    "services": get_services_available_amount(unit.id),
                    "assets": get_assets_available_amount(unit.id),
                    "supplies": get_supplies_available_amount(unit.id),
                }
            },
        }

        return Response(data, status=status.HTTP_200_OK)


class UnitsListView(APIView):
    """
    GET /api/v1/core/units/
    Lista todas las unidades ejecutoras activas.
    
    Requiere autenticación.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import ExecutingUnit
        
        units = ExecutingUnit.objects.filter(is_active=True).order_by('name')
        unit_data = []
        
        for unit in units:
            unit_data.append({
                "id": unit.id,
                "name": unit.name,
                "code": unit.code,
                "unit_type": unit.unit_type,
                "acronym": unit.acronym,
                "affiliation": {
                    "id": unit.affiliation.id,
                    "name": unit.affiliation.name
                } if unit.affiliation else None,
                "is_active": unit.is_active,
            })
        
        return Response(unit_data, status=status.HTTP_200_OK)






    
     

