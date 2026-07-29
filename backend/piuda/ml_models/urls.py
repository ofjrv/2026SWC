from django.urls import path

from . import views

urlpatterns = [
    path("status/", views.ModelStatusView.as_view(), name="ml-model-status"),
    path("retrain/", views.ModelRetrainView.as_view(), name="ml-model-retrain"),
]
