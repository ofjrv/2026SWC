from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

urlpatterns = [
    path("signup/", views.SignupView.as_view(), name="accounts-signup"),
    path("login/", TokenObtainPairView.as_view(), name="accounts-login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="accounts-token-refresh"),
    path("logout/", views.LogoutView.as_view(), name="accounts-logout"),
    path(
        "self-diagnosis/",
        views.SelfDiagnosisView.as_view(),
        name="accounts-self-diagnosis",
    ),
    path("profile/", views.ProfileView.as_view(), name="accounts-profile"),
]
