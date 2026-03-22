
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def parse_date_range(
        start_str: str | None, 
        end_str: str | None
        ) -> tuple[date, date] | None:
    """
    Intenta convertir dos strings en un rango de fechas. 
    Retorna la tupla de fechas si ambas son válidas, de lo contrario None.
    """
    if not (start_str and end_str):
        return None
    
    try:
        start_date = datetime.strptime(start_str, "%Y-%m-%d").date()
        end_date = datetime.strptime(end_str, "%Y-%m-%d").date()
        return (start_date, end_date)
    except (ValueError, TypeError):
        return None
    

def parse_decimal(value: str) -> Decimal:
    try:
        return Decimal(value)
    except (ValueError, TypeError, InvalidOperation):
        return Decimal("0.00")