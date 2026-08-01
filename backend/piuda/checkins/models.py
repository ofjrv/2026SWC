from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class CheckIn(models.Model):
    class MoodLevel(models.IntegerChoices):
        VERY_BAD = 1, "매우 안좋음"
        BAD = 2, "안좋음"
        NEUTRAL = 3, "보통"
        GOOD = 4, "좋음"
        VERY_GOOD = 5, "매우 좋음"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="checkins"
    )
    date = models.DateField()
    mood_level = models.PositiveSmallIntegerField(
        choices=MoodLevel.choices,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    energy_level = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    sleep_hours = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        validators=[MinValueValidator(0), MaxValueValidator(24)],
    )
    mood_score = models.DecimalField(max_digits=5, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(fields=["user", "date"], name="unique_user_checkin_date")
        ]

    def __str__(self):
        return f"{self.user_id} {self.date} ({self.mood_level})"