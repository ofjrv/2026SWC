from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


class SignupTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts-signup")

    def test_signup_success(self):
        response = self.client.post(
            self.url,
            {"email": "new@piuda.com", "password": "sturdy-passw0rd", "nickname": "새싹"},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="new@piuda.com")
        self.assertEqual(user.nickname, "새싹")
        self.assertFalse(user.self_diagnosis_completed)
        self.assertNotEqual(user.password, "sturdy-passw0rd")
        self.assertTrue(user.check_password("sturdy-passw0rd"))

    def test_signup_duplicate_email(self):
        User.objects.create_user(
            email="dup@piuda.com", password="sturdy-passw0rd", nickname="기존"
        )

        response = self.client.post(
            self.url,
            {"email": "dup@piuda.com", "password": "sturdy-passw0rd", "nickname": "새유저"},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_signup_weak_password_rejected(self):
        response = self.client.post(
            self.url,
            {"email": "weak@piuda.com", "password": "1234", "nickname": "약함"},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="weak@piuda.com").exists())


class LoginTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts-login")
        self.user = User.objects.create_user(
            email="login@piuda.com", password="sturdy-passw0rd", nickname="로그인"
        )

    def test_login_success(self):
        response = self.client.post(
            self.url, {"email": "login@piuda.com", "password": "sturdy-passw0rd"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_invalid_credentials(self):
        response = self.client.post(
            self.url, {"email": "login@piuda.com", "password": "wrong-password"}
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class TokenRefreshTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts-token-refresh")
        self.user = User.objects.create_user(
            email="refresh@piuda.com", password="sturdy-passw0rd", nickname="리프레시"
        )

    def test_token_refresh_success(self):
        refresh = RefreshToken.for_user(self.user)

        response = self.client.post(self.url, {"refresh": str(refresh)})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_token_refresh_invalid_token(self):
        response = self.client.post(self.url, {"refresh": "not-a-real-token"})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class LogoutTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts-logout")
        self.refresh_url = reverse("accounts-token-refresh")
        self.user = User.objects.create_user(
            email="logout@piuda.com", password="sturdy-passw0rd", nickname="로그아웃"
        )

    def _authenticate(self):
        refresh = RefreshToken.for_user(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        return refresh

    def test_logout_blacklists_refresh_token(self):
        refresh = self._authenticate()

        response = self.client.post(self.url, {"refresh": str(refresh)})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        retry = self.client.post(self.refresh_url, {"refresh": str(refresh)})
        self.assertEqual(retry.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_requires_authentication(self):
        refresh = RefreshToken.for_user(self.user)

        response = self.client.post(self.url, {"refresh": str(refresh)})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class SelfDiagnosisTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts-self-diagnosis")
        self.user = User.objects.create_user(
            email="diag@piuda.com", password="sturdy-passw0rd", nickname="진단"
        )
        refresh = RefreshToken.for_user(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")

    def _payload(self, **overrides):
        payload = {
            "weight_schedule": "40.00",
            "weight_stranger": "30.00",
            "weight_weather": "30.00",
            "sleep_hours_baseline": "7.5",
        }
        payload.update(overrides)
        return payload

    def test_self_diagnosis_first_submission_succeeds(self):
        response = self.client.post(self.url, self._payload())

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.user.refresh_from_db()
        self.assertTrue(self.user.self_diagnosis_completed)
        self.assertEqual(self.user.weight_schedule, Decimal("40.00"))
        self.assertEqual(self.user.sleep_hours_baseline, Decimal("7.5"))

    def test_self_diagnosis_second_submission_rejected(self):
        first = self.client.post(self.url, self._payload())
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        second = self.client.post(self.url, self._payload(weight_schedule="90.00"))

        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertEqual(self.user.weight_schedule, Decimal("40.00"))

    def test_self_diagnosis_sleep_hours_out_of_range_rejected(self):
        response = self.client.post(self.url, self._payload(sleep_hours_baseline="24.5"))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_self_diagnosis_sleep_hours_not_half_step_rejected(self):
        response = self.client.post(self.url, self._payload(sleep_hours_baseline="7.3"))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_self_diagnosis_requires_authentication(self):
        self.client.credentials()

        response = self.client.post(self.url, self._payload())

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ProfileTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts-profile")
        self.user = User.objects.create_user(
            email="profile@piuda.com",
            password="sturdy-passw0rd",
            nickname="프로필",
            weight_schedule=Decimal("40.00"),
            weight_stranger=Decimal("30.00"),
            weight_weather=Decimal("30.00"),
            sleep_hours_baseline=Decimal("7.0"),
            self_diagnosis_completed=True,
        )
        refresh = RefreshToken.for_user(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")

    def test_profile_get_returns_expected_fields(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["nickname"], "프로필")
        self.assertEqual(response.data["email"], "profile@piuda.com")
        self.assertEqual(response.data["sleep_hours_baseline"], "7.0")

    def test_profile_patch_updates_weights_and_sleep_hours(self):
        response = self.client.patch(
            self.url,
            {
                "weight_schedule": "50.00",
                "sleep_hours_baseline": "8.0",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.weight_schedule, Decimal("50.00"))
        self.assertEqual(self.user.sleep_hours_baseline, Decimal("8.0"))

    def test_profile_patch_rejects_invalid_sleep_hours(self):
        response = self.client.patch(self.url, {"sleep_hours_baseline": "7.25"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_profile_requires_authentication(self):
        self.client.credentials()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
