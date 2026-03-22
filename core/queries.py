from django.shortcuts import get_object_or_404
from .models import Category
from django.db.models.query import QuerySet

def get_categories_queryset() -> QuerySet[Category]:
    return Category.objects.all().order_by("name")

def get_category(*, category_id: int) -> Category:
    return get_object_or_404(Category, id=category_id, is_active=True)


def get_excecuting_units_queryset(is_active: bool | None = None) -> QuerySet:
    from core.models import ExecutingUnit
    if is_active is None:
        return ExecutingUnit.objects.all().order_by("name")
    return ExecutingUnit.objects.filter(is_active=is_active).order_by("name")



def get_executing_unit_budget(executing_unit_id: int, year: int| None = None):
    if year is None:
        from django.utils import timezone
        year = timezone.now().year
    from core.models import AnnualBudget
    return AnnualBudget.objects.filter(executing_unit_id=executing_unit_id, year=year, is_active=True).first()