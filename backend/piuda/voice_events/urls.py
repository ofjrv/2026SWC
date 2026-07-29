from django.urls import path

from . import views

urlpatterns = [
    path("", views.VoiceEventListCreateView.as_view(), name="voice-event-list-create"),
    path("<int:pk>/", views.VoiceEventDetailView.as_view(), name="voice-event-detail"),
]
