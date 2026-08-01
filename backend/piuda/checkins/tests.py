from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User

from .models import CheckIn
from .services import convert_mood_level_to_score
from .signals import checkin_created


def auth_headers_for(user):
    refresh = RefreshToken.for_user(user)
    return {"HTTP_AUTHORIZATION": f"Bearer {refresh.access_token}"}


class MoodScoreConversionTests(TestCase):
    def test_boundary_and_midpoint_values(self):
        self.assertEqual(convert_mood_level_to_score(1), Decimal("0"))
        self.assertEqual(convert_mood_level_to_score(2), Decimal("25"))
        self.assertEqual(convert_mood_level_to_score(3), Decimal("50"))
        self.assertEqual(convert_mood_level_to_score(4), Decimal("75"))
        self.assertEqual(convert_mood_level_to_score(5), Decimal("100"))


class CheckinListCreateViewTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="checkin@piuda.com", password="sturdy-passw0rd", nickname="체크인유저"
        )
        self.other_user = User.objects.create_user(
            email="other-checkin@piuda.com", password="sturdy-passw0rd", nickname="타인"
        )
        self.client.credentials(**auth_headers_for(self.user))
        self.url = reverse("checkin-list-create")

    def _payload(self, **overrides):
        base = {"mood_level": 4, "energy_level": 3, "sleep_hours": "7.5"}
        base.update(overrides)
        return base

    def test_post_creates_checkin_for_today_with_converted_score(self):
        response = self.client.post(self.url, self._payload(mood_level=4))

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["mood_level"], 4)
        self.assertEqual(response.data["mood_score"], "75.00")
        self.assertEqual(response.data["date"], str(timezone.localdate()))

    def test_post_requires_sleep_hours(self):
        response = self.client.post(self.url, {"mood_level": 4, "energy_level": 3})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("sleep_hours", response.data["error"]["fields"])

    def test_post_duplicate_same_day_rejected(self):
        first = self.client.post(self.url, self._payload(mood_level=3))
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        second = self.client.post(self.url, self._payload(mood_level=5))

        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CheckIn.objects.count(), 1)
        self.assertEqual(CheckIn.objects.first().mood_level, 3)

    def test_post_rejects_out_of_range_mood_level(self):
        too_low = self.client.post(self.url, self._payload(mood_level=0))
        too_high = self.client.post(self.url, self._payload(mood_level=6))

        self.assertEqual(too_low.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(too_high.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_requires_start_and_end_date(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_returns_only_own_checkins_within_range(self):
        CheckIn.objects.create(
            user=self.user,
            date="2026-07-10",
            mood_level=4,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=Decimal("75.00"),
        )
        CheckIn.objects.create(
            user=self.other_user,
            date="2026-07-10",
            mood_level=1,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=Decimal("0.00"),
        )

        response = self.client.get(
            self.url, {"start_date": "2026-07-01", "end_date": "2026-07-31"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["mood_level"], 4)

    def test_endpoints_require_authentication(self):
        self.client.credentials()

        list_response = self.client.get(
            self.url, {"start_date": "2026-07-01", "end_date": "2026-07-31"}
        )
        post_response = self.client.post(self.url, {"mood_level": 3})

        self.assertEqual(list_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(post_response.status_code, status.HTTP_401_UNAUTHORIZED)


class CheckinDetailViewTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="detail@piuda.com", password="sturdy-passw0rd", nickname="상세유저"
        )
        self.other_user = User.objects.create_user(
            email="other-detail@piuda.com", password="sturdy-passw0rd", nickname="타인2"
        )
        self.checkin = CheckIn.objects.create(
            user=self.user,
            date="2026-07-15",
            mood_level=3,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=Decimal("50.00"),
        )
        self.client.credentials(**auth_headers_for(self.user))
        self.url = reverse("checkin-detail", args=["2026-07-15"])

    def test_get_detail_success(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["mood_level"], 3)
        self.assertEqual(response.data["mood_score"], "50.00")

    def test_get_detail_invalid_date_format_rejected(self):
        response = self.client.get(reverse("checkin-detail", args=["not-a-date"]))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_detail_not_found(self):
        response = self.client.get(reverse("checkin-detail", args=["2026-01-01"]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_detail_of_other_users_checkin_not_found(self):
        CheckIn.objects.create(
            user=self.other_user,
            date="2026-07-20",
            mood_level=5,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=Decimal("100.00"),
        )

        response = self.client.get(reverse("checkin-detail", args=["2026-07-20"]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_patch_updates_mood_level_and_recalculates_score(self):
        response = self.client.patch(
            self.url, {"mood_level": 5, "energy_level": 3, "sleep_hours": "7.5"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["mood_level"], 5)
        self.assertEqual(response.data["mood_score"], "100.00")
        self.checkin.refresh_from_db()
        self.assertEqual(self.checkin.mood_level, 5)

    def test_patch_nonexistent_checkin_returns_404(self):
        response = self.client.patch(
            reverse("checkin-detail", args=["2026-01-01"]), {"mood_level": 2}
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CheckinCreatedSignalTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="signal@piuda.com", password="sturdy-passw0rd", nickname="시그널유저"
        )
        self.client.credentials(**auth_headers_for(self.user))
        self.url = reverse("checkin-list-create")

    def test_creating_checkin_fires_signal_with_created_instance(self):
        received = []

        def handler(sender, checkin, **kwargs):
            received.append(checkin)

        checkin_created.connect(handler)
        try:
            response = self.client.post(
                self.url, {"mood_level": 4, "energy_level": 3, "sleep_hours": "7.5"}
            )
        finally:
            checkin_created.disconnect(handler)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].mood_level, 4)

    def test_updating_checkin_does_not_fire_signal(self):
        CheckIn.objects.create(
            user=self.user,
            date="2026-07-18",
            mood_level=2,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=Decimal("25.00"),
        )
        received = []

        def handler(sender, checkin, **kwargs):
            received.append(checkin)

        checkin_created.connect(handler)
        try:
            response = self.client.patch(
                reverse("checkin-detail", args=["2026-07-18"]),
                {"mood_level": 4, "energy_level": 3, "sleep_hours": "7.5"},
            )
        finally:
            checkin_created.disconnect(handler)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(received), 0)
