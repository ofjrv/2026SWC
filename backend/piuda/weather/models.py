from django.db import models


class DailyWeather(models.Model):
    date = models.DateField(db_index=True)
    region = models.CharField(max_length=50, db_index=True)

    temperature_avg = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    precipitation_mm = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    cloud_cover_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    humidity_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    source = models.CharField(max_length=30)
    raw_payload = models.JSONField(null=True, blank=True)
    fetched_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["date", "region"], name="unique_weather_date_region")
        ]

    def __str__(self):
        return f"{self.region} {self.date}"
