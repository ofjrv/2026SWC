from django.conf import settings
from django.db import models


class ModelState(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="model_state"
    )
    last_trained_at = models.DateTimeField(null=True, blank=True)
    checkins_used_count = models.PositiveIntegerField(default=0)
    blend_weight = models.DecimalField(max_digits=4, decimal_places=3, default=0)

    def __str__(self):
        return f"{self.user_id} model state"
