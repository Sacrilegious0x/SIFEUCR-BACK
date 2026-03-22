from rest_framework import serializers
from audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "created_at",
            "action",
            "actor",
            "note",
        ]
        read_only_fields = fields

    def get_actor(self, obj):
        if not obj.actor:
            return None
        return {
            "id": obj.actor_id,
            "username": getattr(obj.actor, "username", "") or "",
            "full_name": obj.actor.get_full_name() if hasattr(obj.actor, "get_full_name") else "",
        }