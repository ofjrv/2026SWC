from django.urls import path

from . import views

urlpatterns = [
    path("daily/", views.DailyWeatherView.as_view(), name="weather-daily"),
    path("sync/", views.WeatherSyncView.as_view(), name="weather-sync"),
]
