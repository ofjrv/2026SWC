from django.conf import settings
from django.db import models


class DailyPrediction(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="predictions"
    )
    date = models.DateField()

    cold_score = models.DecimalField(max_digits=5, decimal_places=2)
    warm_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    blend_weight = models.DecimalField(max_digits=4, decimal_places=3)
    voice_offset = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    final_score = models.DecimalField(max_digits=5, decimal_places=2)

    contributions = models.JSONField(default=dict)
    explanation = models.TextField(blank=True, default="")

    calculated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "date"], name="unique_user_prediction_date")
        ]

    def __str__(self):
        return f"{self.user_id} {self.date} ({self.final_score})"
