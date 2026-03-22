from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.core.exceptions import ValidationError

from core.models import ExecutingUnit, TimeStampedModel

class EconomicMovement(TimeStampedModel):
    RESERVATION = "RESERVATION"
    COMITMENT = "COMMITMENT"
    EXECUTED = "EXECUTED"
    TRANSFER = "TRANSFER"
    PENALTY = "PENALTY"
    ADJUSTMENT = "ADJUSTMENT"

    KIND_CHOICES = [
        (RESERVATION, "Reservation"),
        (COMITMENT, "Commitment"),
        (EXECUTED, "Executed"),
        (TRANSFER, "Transfer"),
        (PENALTY, "Penalty"),
        (ADJUSTMENT, "Adjustment"),
    ]

    kind = models.CharField(max_length=20, choices=KIND_CHOICES)

    executing_unit = models.ForeignKey(
        ExecutingUnit,
        on_delete=models.PROTECT,
        related_name="economic_movements",
    )

    ASSETS = "ASSETS"
    SERVICES = "SERVICES"
    SUPPLIES = "SUPPLIES"

    BUDGET_CATEGORY_CHOICES = [
        (ASSETS, "Assets"),
        (SERVICES, "Services"),
        (SUPPLIES, "Supplies"),
    ]

    budget_category = models.CharField(max_length=20, choices=BUDGET_CATEGORY_CHOICES)
    
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.TextField(blank=True)

    target_content_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    
    target_object_id = models.PositiveBigIntegerField(null=True, blank=True)
    target = GenericForeignKey("target_content_type", "target_object_id")

    
    def clean(self):
        super().clean()

        # Si hay target_content_type debe haber target_object_id, y viceversa.
        has_ct = self.target_content_type_id is not None
        has_id = self.target_object_id is not None
        if has_ct != has_id:
            raise ValidationError("target_content_type y target_object_id deben venir juntos o ambos ser null.")

        # Convención recomendada: kind RESERVATION normalmente debería apuntar a una Reservation
        # (esto NO lo fuerzo aquí porque aún no definimos Reservation en core)
        # Si luego querés, lo podemos forzar por ContentType.

    def __str__(self):
        return f"{self.kind} {self.amount} ({self.executing_unit_id})"