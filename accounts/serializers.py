from rest_framework import serializers

class SetActiveUnitSerializer(serializers.Serializer):
    unit_id = serializers.IntegerField(min_value=1)