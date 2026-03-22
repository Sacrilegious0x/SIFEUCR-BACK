from django.db import models
from decimal import Decimal


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True



class AssetRequest(TimestampedModel):
    unit = models.ForeignKey(
        "core.ExecutingUnit",
        on_delete=models.PROTECT,
        related_name="asset_requests",
    )


    UNDER_COES_REVIEW = "UNDER_COES_REVIEW"
    UNDER_SF_REVIEW = "UNDER_SF_REVIEW"
    REQUEST_CHANGES = "REQUEST_CHANGES"
    PROPOSAL_SENT_TO_UNIT = "PROPOSAL_SENT_TO_UNIT"
    COMPLETED = "COMPLETED"
    IN_PROCUREMENT = "IN_PROCUREMENT"
    REJECTED = "REJECTED"



    STATUS_CHOICES = [
        (UNDER_COES_REVIEW, "Under COES review"),
        (UNDER_SF_REVIEW, "Under SF review"),
        (REQUEST_CHANGES, "Request changes"),   
        (PROPOSAL_SENT_TO_UNIT, "Proposal sent to unit"),
        (IN_PROCUREMENT, "In procurement"),
        (REJECTED, "Rejected"),
        (COMPLETED, "Completed"),
    ]

    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=UNDER_COES_REVIEW)

    description = models.TextField(blank=True)

    justification = models.TextField(blank=True)

    def __str__(self):
        return f"AssetRequest #{self.pk}"



class AnnualAsset(TimestampedModel):

    year = models.PositiveIntegerField()

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    estimated_unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    final_unit_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        blank=True,
    )



    is_active = models.BooleanField(default=True)

    def __str__(self):
        # Esto es lo que aparecerá en el HTML
        return self.name



class AssetRequestLine(TimestampedModel):
    request = models.ForeignKey(
        "AssetRequest",
        on_delete=models.CASCADE,
        related_name="lines",
    )

    annual_asset = models.ForeignKey(
        "AnnualAsset",
        on_delete=models.PROTECT,
        related_name="request_lines",
    )

    SEND_TO_UNIT = "SEND_TO_UNIT"
    IN_PROCUREMENT = "IN_PROCUREMENT"
    REJECTED = "REJECTED"
    DELIVERED = "DELIVERED"

    STATUS_CHOICES = [
        (SEND_TO_UNIT, "Sent to unit"),
        (IN_PROCUREMENT, "In procurement"),
        (REJECTED, "Rejected"),
        (DELIVERED, "Delivered"),
    ]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=SEND_TO_UNIT)


    description = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    quantity = models.PositiveIntegerField(default=1)

    
    @property
    def total_price(self):
        return self.quantity * self.unit_cost
    
    @property
    def unit_cost(self):
        if not self.annual_asset_id:
            return Decimal("0")
        return self.annual_asset.estimated_unit_price