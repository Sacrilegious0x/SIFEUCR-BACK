

from rest_framework import serializers

from service_purchases.models import ServicePurchaseRequest


class NewServiceRequestSerializer(serializers.Serializer):
    category_id = serializers.IntegerField()
    description = serializers.CharField()
    justification = serializers.CharField()
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2)


class ServicePurchaseRequestDetailsSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()
    supplier = serializers.SerializerMethodField()
    executing_unit = serializers.CharField()

    category = serializers.SerializerMethodField()

    
   
    description = serializers.CharField()
    justification = serializers.CharField()
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2)
   
    def get_supplier(self, obj):
        supplier = getattr(obj, "supplier", None)
        if supplier is None:
            return None
        return {
            "id": supplier.id,
            "legal_name": supplier.legal_name,
            "trade_name": supplier.trade_name,
        }

    def get_category(self, obj):
        category = getattr(obj, "category", None)
        if category is None:
            return None
        return {
            "id": category.id,
            "name": category.name,
        }
    

    from rest_framework import serializers

class EditServiceRequestSerializer(serializers.Serializer):
    category_id = serializers.IntegerField()
    description = serializers.CharField()
    justification = serializers.CharField()
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2)



class ServicePurchaseRequestListSerializer(serializers.ModelSerializer):
    id_number = serializers.SerializerMethodField()
    supplier = serializers.SerializerMethodField()
    category = serializers.SerializerMethodField()

    class Meta:
        model = ServicePurchaseRequest
        fields = [
            "id",
            "id_number",
            "status",
            "created_at",
            "updated_at",
            "total",
            "description",
            "supplier",
            "category",
        ]

    def get_supplier(self, obj):
        if not getattr(obj, "supplier", None):
            return None
        return {
            "id": obj.supplier.id,
            "id_number": obj.supplier.id_number,
            "legal_name": obj.supplier.legal_name,
            "trade_name": obj.supplier.trade_name,
        }

    def get_id_number(self, obj):
        supplier = getattr(obj, "supplier", None)
        return getattr(supplier, "id_number", None) if supplier else None

    def get_category(self, obj):
        if not getattr(obj, "category", None):
            return None
        return {
            "id": obj.category.id,
            "name": obj.category.name,
        }
    



class ReviewServiceRequestActionSerializer(serializers.Serializer):
    action = serializers.CharField()
    purchase_order_number = serializers.CharField(required=False, allow_blank=True)
    reviewer_note = serializers.CharField(required=False, allow_blank=True)