from django.conf import settings
from django.db import models
from django.utils import timezone


class VoiceEvent(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="voice_events"
    )
    audio_file = models.FileField(upload_to="voice_events/%Y/%m/%d/")
    event_date = models.DateField(default=timezone.localdate)

    transcript = models.TextField(blank=True, default="")
    pitch_mean = models.FloatField(null=True, blank=True)
    speech_rate = models.FloatField(null=True, blank=True)
    energy_mean = models.FloatField(null=True, blank=True)
    intensity = models.DecimalField(max_digits=5, decimal_places=2)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user_id} {self.event_date} ({self.intensity})"
