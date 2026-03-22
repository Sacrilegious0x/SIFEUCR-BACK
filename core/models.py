##core/models.py
from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from decimal import Decimal




#Abstract class to add created_at and updated_at timestamps
class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


#A qué grupo pertenece una unidad ejecutora, ciencias básicas, órganos, sedes, etc.
class Affiliation(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name



class ExecutingUnit(models.Model):
    ASSOCIATION = "ASSOCIATION"
    ORGAN = "ORGAN"
    COMMITTEE = "COMMITTEE"
    COUNCIL = "COUNCIL"
    OTHER = "OTHER"

    UNIT_TYPE_CHOICES = [
        (ASSOCIATION, "Association"),
        (ORGAN, "Organ"),
        (COMMITTEE, "Committee"),
        (COUNCIL, "Council"),
        (OTHER, "Other"),
    ]



    name = models.CharField(null=False, max_length=150)
    code = models.CharField(null=False,max_length=3, unique=True)
    unit_type = models.CharField(max_length=20, choices=UNIT_TYPE_CHOICES, default=OTHER)
    acronym = models.CharField(max_length=10, blank=True)
    affiliation = models.ForeignKey(Affiliation, on_delete=models.PROTECT, related_name="executing_units")
    is_active = models.BooleanField(default=True)



    def __str__(self):
        return f"{self.name}"
    


class Membership(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    executing_unit = models.ForeignKey(ExecutingUnit, on_delete=models.CASCADE, related_name="memberships")
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "executing_unit"],
                name="uniq_membership_user_unit",
            )
        ]

    def __str__(self):
        return f"{self.user.get_username()} - {self.executing_unit.acronym}"
    



class SpecialMembership(TimeStampedModel):
    CONTROLLER_REVIEWER = "CONTROLLER_REVIEWER"
    FINANCES_REVIEWER = "FINANCES_REVIEWER"
    FINANCES_SIGNER = "FINANCES_SIGNER"
    PRESIDENCY_SIGNER = "PRESIDENCY_SIGNER"
    
    PERMISSION_CHOICES = [
        (CONTROLLER_REVIEWER, "Controller Reviewer"),
        (FINANCES_REVIEWER, "Finances Reviewer"),
        (FINANCES_SIGNER, "Finances Signer"),
        (PRESIDENCY_SIGNER, "Presidency Signer"),
    ]

    permission = models.CharField(max_length=30, choices=PERMISSION_CHOICES)

    Membership = models.ForeignKey(Membership, on_delete=models.CASCADE)




#Categorías para clasificar proveedores y compras
class Category(models.Model):
    name = models.CharField("Nombre", max_length=120, unique=True)
    is_active = models.BooleanField("Activa", default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
    


class AnnualBudget(models.Model):
    executing_unit = models.ForeignKey(
        "core.ExecutingUnit",
        on_delete=models.PROTECT,
        related_name="annual_budgets",
    )
    year = models.PositiveIntegerField()


    services_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    assets_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    supplies_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    


    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("executing_unit", "year")]
        ordering = ["-year", "executing_unit__name"]

    def __str__(self):
        return f"{self.executing_unit} - {self.year} - {self.get_anual_amount()}"


    def clean(self):
        super().clean()
        errors = {}
        if self.services_amount < 0:
            errors["services_amount"] = "El presupuesto no puede ser negativo."
        if self.assets_amount < 0:
            errors["assets_amount"] = "El presupuesto no puede ser negativo."
        if self.supplies_amount < 0:
            errors["supplies_amount"] = "El presupuesto no puede ser negativo."
        if errors:
            raise ValidationError(errors)


    def get_anual_amount(self):
        return self.services_amount + self.assets_amount + self.supplies_amount
    

    def get_annual_assets_amount(self):
        return self.assets_amount
    
    def get_annual_services_amount(self):
        return self.services_amount
    
    def get_annual_supplies_amount(self):
        return self.supplies_amount




    def get_semester_assets_amount(self, dt=None):
        return self.assets_amount
    

    def get_semester_services_amount(self, dt=None):
        total = self.cap_for_date(dt)

        services = (total - self.get_semester_assets_amount(dt))* self.services_amount/(self.services_amount + self.supplies_amount) if (self.services_amount + self.supplies_amount) > 0 else Decimal("0.00")
        return services


    def get_semester_supplies_amount(self, dt=None):
        total = self.cap_for_date(dt)

        supplies = (total - self.get_semester_assets_amount(dt))* self.supplies_amount/(self.services_amount + self.supplies_amount) if (self.services_amount + self.supplies_amount) > 0 else Decimal("0.00")
        return supplies


    def cap_for_date(self, dt=None):
        """
        Regla V1: antes del 1 de julio solo se puede ejecutar 70% del anual.
        A partir del 1 de julio: 100%.
        """
        dt = dt or timezone.now()
        cutoff = timezone.datetime(self.year, 7, 1, tzinfo=dt.tzinfo)
        if ExecutingUnit.unit_type==ExecutingUnit.ORGAN:
            # Sin restricción para órganos
            return self.get_anual_amount()
        if dt < cutoff:
            return (self.get_anual_amount() * Decimal("0.70")).quantize(Decimal("0.01") )
        return self.get_anual_amount()
    



class SignatureAuthority(models.Model):
    FINANCES = "FINANCES"
    PRESIDENCY = "PRESIDENCY"
    ROLE_CHOICES = [
        (FINANCES, "Secretaría de Finanzas"),
        (PRESIDENCY, "Presidencia del Directorio"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="signature_authority",
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, unique=True)
    executing_unit = models.ForeignKey(
            ExecutingUnit,
            on_delete=models.PROTECT,
            related_name="signature_authorities",
        )
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} autorizado para firmar como {self.role}"
    



