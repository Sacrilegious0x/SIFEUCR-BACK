##acccounts/models.py


from django.db import models
from django.conf import settings

class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    national_id = models.CharField("Cédula", max_length=15, unique=True)
    student_id = models.CharField("Carné", max_length=10, unique=True)
    phone_number = models.CharField("Teléfono", max_length=30, blank=True)

    def __str__(self):
        return f"Perfil de {self.user.username}"
