# service_purchases/models.py

from __future__ import annotations

from decimal import Decimal
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone
from finances.models import EconomicMovement




class TimeStampedModel(models.Model):
    created_at = models.DateTimeField("Creado", auto_now_add=True)
    updated_at = models.DateTimeField("Actualizado", auto_now=True)

    class Meta:
        abstract = True


class ServicePurchaseRequest(TimeStampedModel):
    """
    V1: Solicitudes de compra de SERVICIOS EXTERNOS.
    """

    # --- Estados del flujo ---
    DRAFT = "DRAFT"
    UNDER_COES_REVIEW = "UNDER_COES_REVIEW"
    UNDER_SF_REVIEW = "UNDER_SF_REVIEW"
    REQUEST_CHANGES = "REQUEST_CHANGES"
    AWAITING_SF_SIGNATURE = "AWAITING_SF_SIGNATURE"
    AWAITING_PRESIDENT_SIGNATURE = "AWAITING_PRESIDENT_SIGNATURE"
    APPROVED = "APPROVED"
    PAYMENT_REQUESTED = "PAYMENT_REQUESTED"
    PAYMENT_PROCESSED = "PAYMENT_PROCESSED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"

    STATUS_CHOICES = [
        (DRAFT, "Draft"),
        (UNDER_COES_REVIEW, "Under COES review"),
        (UNDER_SF_REVIEW, "Under SF review"),
        (AWAITING_SF_SIGNATURE, "Awaiting SF signature"),
        (AWAITING_PRESIDENT_SIGNATURE, "Awaiting President signature"),
        (REQUEST_CHANGES, "Request changes"),
        (APPROVED, "Approved"),
        (PAYMENT_REQUESTED, "Payment requested"),
        (PAYMENT_PROCESSED, "Payment processed"),
        (REJECTED, "Rejected"),
        (CANCELLED, "Cancelled"),
    ]

    # --- Relaciones ---
    executing_unit = models.ForeignKey(
        "core.ExecutingUnit",
        on_delete=models.PROTECT,
        related_name="service_requests",
    )
    category = models.ForeignKey(
        "core.Category",
        on_delete=models.PROTECT,
        related_name="service_requests",
    )
    supplier = models.ForeignKey(
        "suppliers.Supplier",
        on_delete=models.PROTECT,
        related_name="service_requests",
    )

    # --- Contenido ---
    description = models.TextField("Descripción")
    justification = models.TextField("Justificación")
    requester_note = models.TextField("Nota del solicitante", blank=True)
    purchase_order_number = models.CharField("Orden de compra", max_length=50, blank=True)

    # --- Montos ---
    subtotal = models.DecimalField("Subtotal", max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField("IVA", max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total = models.DecimalField("Total", max_digits=14, decimal_places=2, default=Decimal("0.00"))

    # --- Estado y Control ---
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=DRAFT)
    # OJO: si ya tenés TimeStampedModel.updated_at auto_now=True, este campo es redundante.
    updated_at = models.DateTimeField("Actualizado", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Solicitud de compra de servicio"
        verbose_name_plural = "Solicitudes de compra de servicios"
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["executing_unit", "created_at"]),
            models.Index(fields=["supplier", "created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(subtotal__gte=0) & models.Q(tax_amount__gte=0) & models.Q(total__gte=0),
                name="spr_amounts_non_negative",
            ),
        ]

    def __str__(self):
        return f"ServiceRequest #{self.pk} - {self.executing_unit} - {self.status}"

    # --- Validaciones de negocio ---
    def clean(self):
        super().clean()

        expected = (self.subtotal or Decimal("0.00")) + (self.tax_amount or Decimal("0.00"))
        if self.total is None:
            self.total = expected
        if self.total != expected:
            raise ValidationError({"total": f"Total debe ser Subtotal + IVA ({expected})."})

        if hasattr(self.category, "is_active") and not self.category.is_active:
            raise ValidationError({"category": "La categoría seleccionada no está activa."})

        if self.supplier_id and self.category_id:
            if hasattr(self.supplier, "categories"):
                if not self.supplier.categories.filter(id=self.category_id).exists():
                    raise ValidationError({"category": "La categoría no pertenece al proveedor seleccionado."})




    # --- Balances Financieros ---
    def spr_reservations_balance(self) -> Decimal:
        ct = ContentType.objects.get_for_model(self.__class__)
        return (
            EconomicMovement.objects
            .filter(
                target_content_type=ct,
                target_object_id=self.pk,
                kind=EconomicMovement.RESERVATION,
            ).aggregate(total=Sum("amount"))
        )["total"] or Decimal("0.00")


    def spr_commitments_balance(self) -> Decimal:
        ct = ContentType.objects.get_for_model(self.__class__)
        return (
            EconomicMovement.objects
            .filter(
                target_content_type=ct,
                target_object_id=self.pk,
                kind=EconomicMovement.COMITMENT,
            )   .aggregate(total=Sum("amount"))
        )["total"] or Decimal("0.00")

    

    # --- Métodos que tocan < 3 tablas (se quedan aquí) ---
    def request_payment(self, *, user) -> tuple[bool, str | None]:
        if self.status != self.APPROVED:
            raise ValidationError("Solo se puede solicitar pago de una solicitud aprobada.")

        # 2 tablas: SPR + Audit
        from django.db import transaction
        from audit.services import audit_log

        with transaction.atomic():
            self.status = self.PAYMENT_REQUESTED
            self.updated_at = timezone.now()
            self.save(update_fields=["status", "updated_at"])


            audit_log(
                actor=user,
                action="payment_requested",
                note=f"La solicitud de compra #{self.id} ha solicitado el pago.",
                target=self,
            )

        return True, None




