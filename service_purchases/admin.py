# service_purchases/admin.py

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import ServicePurchaseRequest
from .services import (
    submit_request,
    cancel_spr,
)


@admin.register(ServicePurchaseRequest)
class ServicePurchaseRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "executing_unit",
        "supplier",
        "category",
        "total",
        "status",
        "created_at",
    )
    list_filter = (
        "status",
        "executing_unit",
        "category",
        "supplier",
    )
    search_fields = (
        "description",
        "justification",
        "supplier__legal_name",
        "supplier__trade_name",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )

    autocomplete_fields = ("executing_unit", "supplier", "category")

    actions = (
        "send_to_review",
        "cancel_selected",
    )

    @admin.action(description="Enviar a revisión")
    def send_to_review(self, request, queryset):
        ok, err = 0, 0
        with transaction.atomic():
            for spr in queryset.select_for_update():
                try:
                    submit_request(spr)
                    ok += 1
                except ValidationError as e:
                    err += 1
                    self.message_user(request, f"#{spr.id}: {e}", level=messages.ERROR)

        if ok:
            self.message_user(request, f"{ok} solicitud(es) enviadas a revisión.", level=messages.SUCCESS)
        if err:
            self.message_user(request, f"{err} solicitud(es) con error.", level=messages.ERROR)

    @admin.action(description="Cancelar")
    def cancel_selected(self, request, queryset):
        ok, err = 0, 0
        with transaction.atomic():
            for spr in queryset.select_for_update():
                try:
                    cancel_spr(spr)
                    ok += 1
                except ValidationError as e:
                    err += 1
                    self.message_user(request, f"#{spr.id}: {e}", level=messages.ERROR)

        if ok:
            self.message_user(request, f"{ok} solicitud(es) canceladas.", level=messages.SUCCESS)
        if err:
            self.message_user(request, f"{err} solicitud(es) con error.", level=messages.ERROR)
