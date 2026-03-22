
from decimal import Decimal
from django.forms import ValidationError


def check_spr_fields_not_empty(
    *,
    category_id: int,
    description: str,
    justification: str,
    subtotal: str,
) -> None:
    if not category_id:
        raise ValidationError("La categoría es obligatoria.")
    
    if not description:
        raise ValidationError("La descripción es obligatoria.")
    
    if not justification:
        raise ValidationError("La justificación es obligatoria.")
    
    if not subtotal:
        raise ValidationError("El subtotal es obligatorio.")
    

def check_decimal_non_negative(
    *,
    value: Decimal,
) -> None:
    if value < Decimal("0.00"):
        raise ValidationError("El valor no puede ser negativo.")