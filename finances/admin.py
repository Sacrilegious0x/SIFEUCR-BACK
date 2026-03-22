from django.contrib import admin

from .models import EconomicMovement


@admin.register(EconomicMovement)
class EconomicMovementAdmin(admin.ModelAdmin):
    list_display = ("id", "executing_unit", "kind", "amount")
    list_filter = ("kind",)
    search_fields = ("description",)
