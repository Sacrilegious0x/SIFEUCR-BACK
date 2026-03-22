from rest_framework import serializers
from suppliers.models import Supplier, SupplierChangeRequest, SupplierDraft

class SupplierListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["id","id_number" , "trade_name", "province","iban",]


class SupplierCreateRequestSerializer(serializers.Serializer):
    id_number = serializers.CharField(max_length=30)
    legal_name = serializers.CharField(max_length=255)
    trade_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=30, required=False, allow_blank=True)
    province = serializers.ChoiceField(choices=Supplier.PROVINCE_CHOICES)
    iban = serializers.CharField(max_length=34, required=False, allow_blank=True)

    category_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False
    )

    def validate_id_number(self, value):
        normalized = value.strip()

        if Supplier.objects.filter(id_number=normalized).exists():
            raise serializers.ValidationError(
                "Ya existe un proveedor inscrito con ese número de cédula."
            )

        return normalized


class NewSupplierRequestSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    action = serializers.CharField()
    status = serializers.CharField()  # o ChoiceField si lo tienes
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()

    unit = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()

    requester_note = serializers.CharField(required=False, allow_blank=True)
    reviewer_note = serializers.CharField(required=False, allow_blank=True)

    # lo que el usuario envió (draft)
    data = serializers.SerializerMethodField()

    categories = serializers.SerializerMethodField()

    def get_unit(self, obj):
        unit = getattr(obj, "unit", None) or getattr(obj, "executing_unit", None)
        if not unit:
            return None
        return {"id": unit.id, "name": getattr(unit, "name", "")}

    def get_created_by(self, obj):
        draft = getattr(obj, "draft", None)
        u = (
            getattr(obj, "created_by", None)
            or getattr(obj, "user", None)
            or getattr(draft, "created_by", None)
        )
        if not u:
            return None
        return {"id": u.id, "username": getattr(u, "username", "")}

    def get_data(self, obj):
        draft = getattr(obj, "draft", None)
        if not draft:
            return None
        return {
            "id_number": getattr(draft, "id_number", ""),
            "legal_name": getattr(draft, "legal_name", ""),
            "trade_name": getattr(draft, "trade_name", ""),
            "email": getattr(draft, "email", ""),
            "phone_number": getattr(draft, "phone_number", ""),
            "province": getattr(draft, "province", ""),
            "iban": getattr(draft, "iban", ""),
        }

    def get_categories(self, obj):
        draft = getattr(obj, "draft", None)
        qs = getattr(draft, "categories", None) if draft else None
        if qs is None:
            return []
        return [{"id": c.id, "name": c.name} for c in qs.all().only("id", "name")]
    
    


class NewSupplierRequestListSerializer(serializers.ModelSerializer):
    id_number = serializers.CharField(source="draft.id_number", read_only=True)
    trade_name = serializers.CharField(source="draft.trade_name", read_only=True)
    legal_name = serializers.CharField(source="draft.legal_name", read_only=True)

    unit = serializers.SerializerMethodField()

    class Meta:
        model = SupplierChangeRequest
        fields = [
            "id",
            "action",
            "status",
            "created_at",
            "updated_at",
            "id_number",
            "trade_name",
            "legal_name",
            "unit",
        ]

    def get_unit(self, obj):
        if not obj.executing_unit:
            return None
        return {"id": obj.executing_unit_id, "name": obj.executing_unit.name}
    


class SupplierUpdateRequestSerializer(serializers.Serializer):
    legal_name = serializers.CharField(max_length=200)
    trade_name = serializers.CharField(max_length=200, allow_blank=True, required=False)
    iban = serializers.CharField(max_length=34, allow_blank=True, required=False)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=30, allow_blank=True, required=False)
    province = serializers.ChoiceField(choices=SupplierDraft.PROVINCE_CHOICES)

    category_ids = serializers.ListField(
        child=serializers.IntegerField(),
        allow_empty=False,
    )




class ReviewSupplierChangeRequestSerializer(serializers.Serializer):
    ACTION_APPROVE = "approve"
    ACTION_REJECT = "reject"
    ACTION_REQUEST_CHANGES = "request_changes"

    ACTION_CHOICES = [
        (ACTION_APPROVE, "Approve"),
        (ACTION_REJECT, "Reject"),
        (ACTION_REQUEST_CHANGES, "Request changes"),
    ]

    action = serializers.ChoiceField(choices=ACTION_CHOICES)
    reason = serializers.CharField(required=False, allow_blank=True)