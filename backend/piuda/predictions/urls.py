from django.urls import path

from . import views

urlpatterns = [
    path("monthly/", views.MonthlyPredictionView.as_view(), name="prediction-monthly"),
    path("daily/", views.DailyPredictionView.as_view(), name="prediction-daily"),
]
