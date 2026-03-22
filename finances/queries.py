
from decimal import Decimal
from .models import EconomicMovement  
from django.db.models import Sum



def get_executing_unit_movements(
    *,
    executing_unit_id: int,
    year: int | None = None,
    kind: str | None = None,
):
    qs = EconomicMovement.objects.filter(executing_unit_id=executing_unit_id)

    if year is not None:
        qs = qs.filter(created_at__year=year)

    if kind is not None:
        qs = qs.filter(kind=kind)

    return qs


def get_executing_unit_reservations_balance(
        executing_unit_id: int, 
        year: int | None = None
        ) -> Decimal:
    return get_executing_unit_movements(
        executing_unit_id=executing_unit_id,
        year=year,
        kind=EconomicMovement.RESERVATION,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")



def get_executing_unit_commitment_balance(
        executing_unit_id: int, 
        year: int | None = None
        ) -> Decimal:
    return get_executing_unit_movements(
        executing_unit_id=executing_unit_id,
        year=year,
        kind=EconomicMovement.COMITMENT,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")



def get_executing_unit_transfer_balance(
        executing_unit_id: int, 
        year: int | None = None
        ) -> Decimal:
    return get_executing_unit_movements(
        executing_unit_id=executing_unit_id,
        year=year,
        kind=EconomicMovement.TRANSFER,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")


def get_executing_unit_penalty_balance(
        executing_unit_id: int, 
        year: int | None = None
        ) -> Decimal:
    return get_executing_unit_movements(
        executing_unit_id=executing_unit_id,
        year=year,
        kind=EconomicMovement.PENALTY,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")


def get_executing_unit_adjustment_balance(
        executing_unit_id: int, 
        year: int | None = None
        ) -> Decimal:
    return get_executing_unit_movements(
        executing_unit_id=executing_unit_id,
        year=year,
        kind=EconomicMovement.ADJUSTMENT,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")


def get_executing_unit_executed_balance(
        executing_unit_id: int, 
        year: int | None = None
        ) -> Decimal:
    return get_executing_unit_movements(
        executing_unit_id=executing_unit_id,
        year=year,
        kind=EconomicMovement.EXECUTED,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")