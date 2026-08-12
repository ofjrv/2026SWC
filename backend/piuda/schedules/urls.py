from django.urls import path

from . import views

urlpatterns = [
    path("", views.ScheduleListCreateView.as_view(), name="schedule-list-create"),
    path("<int:pk>/", views.ScheduleDetailView.as_view(), name="schedule-detail"),
    path(
        "oauth/google/connect/",
        views.GoogleConnectView.as_view(),
        name="schedule-google-connect",
    ),
    path(
        "oauth/google/callback/",
        views.GoogleCallbackView.as_view(),
        name="schedule-google-callback",
    ),
    path(
        "oauth/google/status/",
        views.GoogleConnectionStatusView.as_view(),
        name="schedule-google-status",
    ),
    path("sync/", views.ScheduleSyncView.as_view(), name="schedule-sync"),
]
