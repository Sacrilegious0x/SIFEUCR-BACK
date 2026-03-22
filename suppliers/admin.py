from django.contrib import admin, messages
from django.db import transaction
from django.utils import timezone

from audit.services import audit_log
from .models import Supplier, SupplierDraft, SupplierChangeRequest


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("id_number", "trade_name", "legal_name", "categories_list", "is_active")
    search_fields = ("id_number", "trade_name", "legal_name", "iban", "categories__name")
    list_filter = ("is_active", "categories")
    filter_horizontal = ("categories",)
    readonly_fields = ("approved_by", "approved_at", "created_at", "updated_at")

    def categories_list(self, obj):
        return ", ".join(obj.categories.values_list("name", flat=True))
    categories_list.short_description = "Categorías"


@admin.register(SupplierDraft)
class SupplierDraftAdmin(admin.ModelAdmin):
    list_display = ("trade_name", "legal_name", "id_number", "categories_list", "created_by", "created_at")
    search_fields = ("trade_name", "legal_name", "id_number", "iban", "categories__name")
    list_filter = ("categories",)
    filter_horizontal = ("categories",)
    readonly_fields = ("created_at", "updated_at")

    def categories_list(self, obj):
        return ", ".join(obj.categories.values_list("name", flat=True))
    categories_list.short_description = "Categorías"




@admin.register(SupplierChangeRequest)
class SupplierChangeRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "action", "status", "executing_unit", "supplier", "draft", "requester", "created_at")
    search_fields = (
        "supplier__legal_name",
        "supplier__trade_name",
        "supplier__id_number",
        "draft__legal_name",
        "draft__trade_name",
        "draft__id_number",
        "executing_unit__name",
        "executing_unit__acronym",
        "draft__created_by__username",
        "draft__created_by__email",
    )
    list_filter = ("action", "status", "executing_unit", "created_at")
    readonly_fields = ("created_at", "updated_at")

    actions = ("mark_under_review", "request_changes", "approve_selected", "reject_selected")

    @admin.display(description="Solicitante")
    def requester(self, obj: SupplierChangeRequest):
        if obj.draft_id and obj.draft.created_by_id:
            return obj.draft.created_by
        return "—"

    @admin.action(description="Marcar como UNDER_REVIEW")
    def mark_under_review(self, request, queryset):
        updated = queryset.exclude(status=SupplierChangeRequest.APPROVED).exclude(status=SupplierChangeRequest.REJECTED)\
            .update(status=SupplierChangeRequest.UNDER_REVIEW)
        self.message_user(request, f"{updated} solicitud(es) marcadas como UNDER_REVIEW.", level=messages.INFO)

    @admin.action(description="Marcar como REQUEST_CHANGES")
    def request_changes(self, request, queryset):
        updated = queryset.exclude(status=SupplierChangeRequest.APPROVED).exclude(status=SupplierChangeRequest.REJECTED)\
            .update(status=SupplierChangeRequest.CHANGES_REQUESTED)
        self.message_user(request, f"{updated} solicitud(es) marcadas como REQUEST_CHANGES.", level=messages.WARNING)

    @admin.action(description="Aprobar (crea/actualiza Supplier)")
    def approve_selected(self, request, queryset):
        now = timezone.now()
        approved_count = 0

        with transaction.atomic():
            for cr in queryset.select_related("supplier", "draft"):
                if cr.status == SupplierChangeRequest.APPROVED:
                    continue
                if cr.status == SupplierChangeRequest.REJECTED:
                    continue

                # Validación mínima por acción
                if cr.action == SupplierChangeRequest.CREATE:
                    # Crear supplier oficial desde draft
                    supplier = Supplier.objects.create(
                        legal_name=cr.draft.legal_name,
                        trade_name=cr.draft.trade_name,
                        id_number=cr.draft.id_number,
                        iban=cr.draft.iban,
                        email=cr.draft.email,
                        phone_number=cr.draft.phone_number,
                        province=cr.draft.province,
                        # address=cr.draft.address,  # si lo agregás
                        is_active=True,
                        approved_by=request.user,
                        approved_at=now,
                    )
                    supplier.categories.set(cr.draft.categories.all())
                    cr.supplier = supplier

                elif cr.action == SupplierChangeRequest.UPDATE:
                    if cr.supplier is None:
                        self.message_user(
                            request,
                            f"ChangeRequest {cr.id}: UPDATE requiere supplier asociado.",
                            level=messages.ERROR,
                        )
                        continue

                    # Aplicar cambios del draft al supplier existente
                    s = cr.supplier
                    s.legal_name = cr.draft.legal_name
                    s.trade_name = cr.draft.trade_name
                    s.id_number = cr.draft.id_number
                    s.iban = cr.draft.iban
                    s.email = cr.draft.email
                    s.province = cr.draft.province
                    s.phone_number = cr.draft.phone_number
                    # s.address = cr.draft.address  # si lo agregás
                    s.save(update_fields=[
                        "legal_name",
                        "trade_name",
                        "id_number",
                        "iban",
                        "email",
                        "province",
                        "phone_number",
                        # "address",
                        "updated_at",
                    ])
                    s.categories.set(cr.draft.categories.all())

                # Marcar aprobado
                cr.status = SupplierChangeRequest.APPROVED
                cr.save(update_fields=["supplier", "status", "updated_at"])

                audit_log(
                    actor=request.user,
                    target=cr,
                    action="SUPPLIER_CHANGE_REQUEST_APPROVED",
                    note="Aprobada desde Django Admin.",
                )

                approved_count += 1

        self.message_user(request, f"{approved_count} solicitud(es) aprobadas.", level=messages.SUCCESS)

    @admin.action(description="Rechazar")
    def reject_selected(self, request, queryset):
        now = timezone.now()
        updated = 0

        with transaction.atomic():
            for cr in queryset:
                if cr.status in (SupplierChangeRequest.APPROVED, SupplierChangeRequest.REJECTED):
                    continue
                cr.status = SupplierChangeRequest.REJECTED
                cr.save(update_fields=["status", "updated_at"])

                audit_log(
                    actor=request.user,
                    target=cr,
                    action="SUPPLIER_CHANGE_REQUEST_REJECTED",
                    note="Rechazada desde Django Admin.",
                )
                updated += 1

        self.message_user(request, f"{updated} solicitud(es) rechazadas.", level=messages.ERROR)

