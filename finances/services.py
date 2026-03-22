

from django.utils import timezone

from decimal import Decimal

from core.models import AnnualBudget
from core.queries import get_executing_unit_budget
from finances.models import EconomicMovement
from finances.queries import get_executing_unit_reservations_balance, get_executing_unit_commitment_balance, get_executing_unit_transfer_balance, get_executing_unit_penalty_balance, get_executing_unit_executed_balance, get_executing_unit_adjustment_balance
from django.db.models import Sum
from .models import EconomicMovement


def create_economic_movement(
    *,
    executing_unit,
    kind,
    amount,
    budget_category: str | None = None,
    description: str = "",
    target=None,
):
    

    budget_category = (budget_category or "").strip() or EconomicMovement.SERVICES

    if not has_enough_budget(
        executing_unit_id=executing_unit.id,
        amount=amount,
        budget_category=budget_category,
    ):
        raise ValueError("No hay suficiente presupuesto disponible.")

    em = EconomicMovement(
        executing_unit=executing_unit,
        kind=kind,
        budget_category=budget_category,
        amount=amount,
        description=description,
    )

    if target is not None:
        em.target = target

    em.full_clean()
    em.save()
    return em




def get_assets_available_amount(executing_unit_id: int, year: int| None = None) -> Decimal:
    if year is None:
        year = timezone.now().year

    value = EconomicMovement.objects.filter(
        executing_unit_id=executing_unit_id,
        budget_category=EconomicMovement.ASSETS,
        created_at__year=year,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    value += get_executing_unit_budget(executing_unit_id=executing_unit_id, year=year).get_semester_assets_amount()
    return value



def get_services_available_amount(executing_unit_id: int, year: int| None = None) -> Decimal:
    if year is None:
        year = timezone.now().year

    value = EconomicMovement.objects.filter(
        executing_unit_id=executing_unit_id,
        budget_category=EconomicMovement.SERVICES,
        created_at__year=year,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    value += get_executing_unit_budget(executing_unit_id=executing_unit_id, year=year).get_semester_services_amount()

    return value



def get_supplies_available_amount(executing_unit_id: int, year: int| None = None) -> Decimal:
    if year is None:
        year = timezone.now().year

    value = EconomicMovement.objects.filter(
        executing_unit_id=executing_unit_id,
        budget_category=EconomicMovement.SUPPLIES,
        created_at__year=year,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    value += get_executing_unit_budget(executing_unit_id=executing_unit_id, year=year).get_semester_supplies_amount()

    return value


def has_enough_budget(*,
    executing_unit_id: int,
    amount: Decimal,
    budget_category: str,
    year: int | None = None,
) -> bool:
    if budget_category == EconomicMovement.ASSETS:
        available = get_assets_available_amount(executing_unit_id=executing_unit_id, year=year)
    elif budget_category == EconomicMovement.SERVICES:
        available = get_services_available_amount(executing_unit_id=executing_unit_id, year=year)
    elif budget_category == EconomicMovement.SUPPLIES:
        available = get_supplies_available_amount(executing_unit_id=executing_unit_id, year=year)
    else:
        raise ValueError("Categoría de presupuesto inválida.")

    return available >= amount






def get_budget_summary(
        *, 
        executing_unit_id: int,
        dt= None,
        budget_category=None,
    ) -> dict:

    if dt is None:
        dt = timezone.now()


    year = dt.year

    budget = AnnualBudget.objects.filter(
        executing_unit_id=executing_unit_id,
        year=year,
        is_active=True,
    ).first()


    

    semester_budget = budget.cap_for_date(dt) if budget else Decimal("0.00")

    reserved = get_executing_unit_reservations_balance(executing_unit_id=executing_unit_id, year=year)
    commited = get_executing_unit_commitment_balance(executing_unit_id=executing_unit_id, year=year)
    transfer = get_executing_unit_transfer_balance(executing_unit_id=executing_unit_id, year=year)
    penalty = get_executing_unit_penalty_balance(executing_unit_id=executing_unit_id, year=year)
    executed = get_executing_unit_executed_balance(executing_unit_id=executing_unit_id, year=year)
    adjustment = get_executing_unit_adjustment_balance(executing_unit_id=executing_unit_id, year=year)

    available = semester_budget + reserved + commited + transfer + penalty + executed + adjustment
   

    return {
        "available": available,
        "reserved": reserved,
        "commited": commited,
        "transfer": transfer,
        "penalty": penalty,
        "executed": executed,
        "adjustment": adjustment,
    }
