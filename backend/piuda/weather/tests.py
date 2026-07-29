from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User

from .models import DailyWeather
from .services import WeatherFeatures, WeatherProviderError


def make_features(**overrides):
    defaults = {
        "temperature_avg": 24.5,
        "precipitation_mm": 0.0,
        "cloud_cover_percent": 40.0,
        "humidity_percent": 55.0,
        "raw_payload": {"mock": True},
    }
    defaults.update(overrides)
    return WeatherFeatures(**defaults)


def make_mock_provider(fetch_range=None):
    provider = MagicMock()
    provider.name = "mock-provider"

    if fetch_range is not None:
        provider.fetch_range = fetch_range
    else:

        def default_fetch_range(start_date, end_date, region=None):
            days = (end_date - start_date).days + 1
            return {start_date + timedelta(days=i): make_features() for i in range(days)}

        provider.fetch_range = MagicMock(side_effect=default_fetch_range)
    return provider


class DailyWeatherViewTests(APITestCase):
    def setUp(self):
        self.url = reverse("weather-daily")

    def test_missing_params_rejected(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_date_and_range_together_rejected(self):
        response = self.client.get(
            self.url,
            {"date": "2026-07-28", "start_date": "2026-07-01", "end_date": "2026-07-31"},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_start_date_after_end_date_rejected(self):
        response = self.client.get(
            self.url, {"start_date": "2026-07-31", "end_date": "2026-07-01"}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("weather.services.get_weather_provider")
    def test_single_date_cache_hit_skips_provider(self, mock_get_provider):
        DailyWeather.objects.create(
            date=date(2026, 7, 28),
            region="seoul",
            temperature_avg=20,
            precipitation_mm=0,
            cloud_cover_percent=10,
            humidity_percent=50,
            source="cached",
        )

        response = self.client.get(self.url, {"date": "2026-07-28"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["source"], "cached")
        mock_get_provider.assert_not_called()

    @patch("weather.services.get_weather_provider")
    def test_single_date_cache_miss_fetches_and_caches(self, mock_get_provider):
        mock_get_provider.return_value = make_mock_provider()

        response = self.client.get(self.url, {"date": "2026-07-28"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["source"], "mock-provider")
        self.assertEqual(DailyWeather.objects.count(), 1)
        mock_get_provider.return_value.fetch_range.assert_called_once_with(
            date(2026, 7, 28), date(2026, 7, 28), "seoul"
        )

    @patch("weather.services.get_weather_provider")
    def test_provider_error_returns_502(self, mock_get_provider):
        mock_get_provider.return_value = make_mock_provider(
            fetch_range=MagicMock(side_effect=WeatherProviderError("외부 API 다운"))
        )

        response = self.client.get(self.url, {"date": "2026-07-28"})

        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertIn("error", response.data)
        self.assertEqual(response.data["error"]["code"], "WeatherServiceUnavailable")

    @patch("weather.services.get_weather_provider")
    def test_range_only_makes_a_single_batched_call_for_missing_dates(self, mock_get_provider):
        DailyWeather.objects.create(
            date=date(2026, 7, 1),
            region="seoul",
            temperature_avg=20,
            precipitation_mm=0,
            cloud_cover_percent=10,
            humidity_percent=50,
            source="cached",
        )
        DailyWeather.objects.create(
            date=date(2026, 7, 2),
            region="seoul",
            temperature_avg=21,
            precipitation_mm=0,
            cloud_cover_percent=10,
            humidity_percent=50,
            source="cached",
        )
        mock_get_provider.return_value = make_mock_provider()

        response = self.client.get(
            self.url, {"start_date": "2026-07-01", "end_date": "2026-07-05"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 5)
        self.assertEqual(DailyWeather.objects.count(), 5)
        # 5일 요청, 2일은 이미 캐시됨 -> 나머지 3일(7/3~7/5)을 단 1번의 요청으로 가져와야 함
        mock_get_provider.return_value.fetch_range.assert_called_once_with(
            date(2026, 7, 3), date(2026, 7, 5), "seoul"
        )


class WeatherSyncViewTests(APITestCase):
    def setUp(self):
        self.url = reverse("weather-sync")
        self.admin = User.objects.create_user(
            email="admin@piuda.com",
            password="sturdy-passw0rd",
            nickname="관리자",
            is_staff=True,
        )
        self.regular_user = User.objects.create_user(
            email="user@piuda.com", password="sturdy-passw0rd", nickname="일반유저"
        )

    def _auth_as(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")

    def test_sync_requires_authentication(self):
        response = self.client.post(
            self.url, {"start_date": "2026-07-01", "end_date": "2026-07-02"}
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_sync_rejects_non_admin(self):
        self._auth_as(self.regular_user)

        response = self.client.post(
            self.url, {"start_date": "2026-07-01", "end_date": "2026-07-02"}
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @patch("weather.services.get_weather_provider")
    def test_sync_force_refreshes_existing_cache(self, mock_get_provider):
        DailyWeather.objects.create(
            date=date(2026, 7, 1),
            region="seoul",
            temperature_avg=10,
            precipitation_mm=0,
            cloud_cover_percent=0,
            humidity_percent=0,
            source="stale",
        )
        mock_get_provider.return_value = make_mock_provider(
            fetch_range=MagicMock(
                return_value={date(2026, 7, 1): make_features(temperature_avg=99)}
            )
        )
        self._auth_as(self.admin)

        response = self.client.post(
            self.url, {"start_date": "2026-07-01", "end_date": "2026-07-01"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        weather = DailyWeather.objects.get(date=date(2026, 7, 1), region="seoul")
        self.assertEqual(weather.source, "mock-provider")
        self.assertEqual(float(weather.temperature_avg), 99.0)
