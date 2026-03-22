###core/admin.py

from django.contrib import admin
from .models import Affiliation, Category, ExecutingUnit, Membership, AnnualBudget, SignatureAuthority, SpecialMembership

@admin.register(Affiliation)
class AffiliationAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at", "updated_at")
    search_fields = ("name",)
    list_filter = ("is_active",)


@admin.register(ExecutingUnit)
class ExecutingUnitAdmin(admin.ModelAdmin):
    list_display = ("code", "acronym", "name", "unit_type", "affiliation")
    search_fields = ("name", "code", "acronym")
    list_filter = ("unit_type", "affiliation", "is_active")


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "executing_unit", "created_at", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("user__username", "executing_unit__name", "executing_unit__acronym")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)



@admin.register(SignatureAuthority)
class SignatureAuthorityAdmin(admin.ModelAdmin):
    list_display = ("user", "executing_unit", "role", "is_active", "created_at")
    list_filter = ("role", "is_active", "executing_unit")
    search_fields = ("user__username", "executing_unit__name", "executing_unit__acronym")



@admin.register(AnnualBudget)
class AnnualBudgetAdmin(admin.ModelAdmin):
    list_display = ("executing_unit", "year", "is_active", "created_at", "updated_at")
    list_filter = ("year", "is_active", "executing_unit")
    search_fields = ("executing_unit__name", "executing_unit__acronym")
    autocomplete_fields = ("executing_unit",)
    ordering = ("-year", "executing_unit__name")


@admin.register(SpecialMembership)
class SpecialMembershipAdmin(admin.ModelAdmin):
    list_display = ("Membership", "permission")