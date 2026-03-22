from django.conf import settings
from django.db import models



class TimeStampedModel(models.Model):
    created_at = models.DateTimeField("Creado", auto_now_add=True)
    updated_at = models.DateTimeField("Actualizado", auto_now=True)

    class Meta:
        abstract = True


class AuditLog(TimeStampedModel):
    """
    Bitácora central (Audit Log) del sistema.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )

    action = models.CharField(max_length=100)

    # Referencia al objeto afectado (genérica)
    target_app = models.CharField(max_length=50)
    target_model = models.CharField(max_length=50)
    target_id = models.PositiveBigIntegerField(null=True, blank=True)

    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["target_app", "target_model", "target_id", "created_at"]),
            models.Index(fields=["actor", "created_at"]),
            models.Index(fields=["action", "created_at"]),
        ]

    def __str__(self):
        actor = self.actor.username if self.actor else "SYSTEM/ANON"
        target = f"{self.target_app}.{self.target_model}#{self.target_id}" if self.target_id else f"{self.target_app}.{self.target_model}"
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {actor} {self.action} -> {target}"
