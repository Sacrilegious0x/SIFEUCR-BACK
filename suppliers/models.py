##suppliers/models.py

from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SupplierFields(models.Model):
    """
    Paquete reutilizable de campos de proveedor.
    OJO: es abstracto, no crea tabla.
    """
    legal_name = models.CharField("Razón social", max_length=200)
    trade_name = models.CharField("Nombre comercial", max_length=200)

    id_number = models.CharField("Cédula (física/jurídica/DIMEX)", max_length=30)

    iban = models.CharField("IBAN", max_length=34)

    email = models.EmailField("Correo")
    phone_number = models.CharField("Teléfono", max_length=30, blank=True)
   
    categories = models.ManyToManyField("core.Category", blank=True,)

    SAN_JOSE = "SAN JOSÉ"
    ALAJUELA = "ALAJUELA"
    CARTAGO = "CARTAGO"
    HEREDIA = "HEREDIA"
    GUANACASTE = "GUANACASTE"
    PUNTARENAS = "PUNTARENAS"
    LIMON = "LIMÓN"

    PROVINCE_CHOICES = [
        (SAN_JOSE, "San José"),
        (ALAJUELA, "Alajuela"),
        (CARTAGO, "Cartago"),
        (HEREDIA, "Heredia"),
        (GUANACASTE, "Guanacaste"),
        (PUNTARENAS, "Puntarenas"),
        (LIMON, "Limón"),
    ]

    province = models.CharField(
        "Provincia",
        max_length=20,
        choices=PROVINCE_CHOICES,
        default=SAN_JOSE,
    )

    class Meta:
        abstract = True


class Supplier(SupplierFields, TimeStampedModel):
    id_number = models.CharField("Cédula (física/jurídica/DIMEX)", max_length=30, unique=True)

    is_active = models.BooleanField(default=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='approved_suppliers', null=True, blank=True)

    approved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.legal_name  
    


class SupplierDraft(SupplierFields, TimeStampedModel):
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='supplier_drafts',null=True, blank=True)

    def __str__(self):
        if self.created_by:
            return f"Borrador de {self.trade_name or self.legal_name} creado por {self.created_by.username}"
        return f"Borrador de {self.trade_name or self.legal_name} (anónimo)"




class SupplierChangeRequest(TimeStampedModel):
    """
    Flujo de revisión para:
    - Alta (CREATE): draft -> al aprobar se crea Supplier
    - Cambio (UPDATE): draft -> al aprobar se aplican cambios a Supplier existente
    """

    CREATE = "CREATE"
    UPDATE = "UPDATE"
    ACTION_CHOICES = [
        (CREATE, "Create"),
        (UPDATE, "Update"),
    ]


    UNDER_REVIEW = "UNDER_REVIEW" 
    CHANGES_REQUESTED = "CHANGES_REQUESTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    STATUS_CHOICES = [
        (UNDER_REVIEW, "Under review"),
        (CHANGES_REQUESTED, "Changes requested"),
        (APPROVED, "Approved"),
        (REJECTED, "Rejected"),
    ]

    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=UNDER_REVIEW)

    # UPDATE: supplier es requerido
    # CREATE: supplier es null hasta que se apruebe y se cree
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="change_requests",
        null=True,
        blank=True,
    )

    # Datos propuestos siempre viven en un draft
    draft = models.OneToOneField(
        SupplierDraft,
        on_delete=models.PROTECT,
        related_name="change_request",
    )

    executing_unit = models.ForeignKey(
        "core.ExecutingUnit",
        on_delete=models.PROTECT,
        related_name="supplier_change_requests",
        null=True,
        blank=True,
    )

   

    requester_note = models.TextField("Nota del solicitante", blank=True)
    reviewer_note = models.TextField("Nota de revisión/decisión", blank=True)


    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    # UPDATE siempre requiere supplier asociado.
                    models.Q(action="UPDATE", supplier__isnull=False)
                    # CREATE: antes de aprobar, supplier debe ser null.
                    | (
                        models.Q(action="CREATE")
                        & ~models.Q(status="APPROVED")
                        & models.Q(supplier__isnull=True)
                    )
                    # CREATE: al aprobar, se asigna supplier.
                    | models.Q(action="CREATE", status="APPROVED", supplier__isnull=False)
                ),
                name="supplier_change_request_action_supplier_consistency",
            ),
        ]


    def __str__(self):
        target = self.supplier_id or "NEW"
        return f"{self.action} supplier ({target}) - {self.status}"



