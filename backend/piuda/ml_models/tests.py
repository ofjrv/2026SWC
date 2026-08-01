from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from checkins.models import CheckIn
from checkins.services import convert_mood_level_to_score
from checkins.signals import checkin_created
from predictions.models import DailyPrediction

from . import services as ml_services
from . import views as ml_views
from .models import ModelState
from .receivers import handle_new_checkin
from .services import retrain_user_model, run_nightly_retrain, users_with_checkins_today


def auth_headers_for(user):
    refresh = RefreshToken.for_user(user)
    return {"HTTP_AUTHORIZATION": f"Bearer {refresh.access_token}"}


class CheckinCreatedReceiverWiringTests(TestCase):
    def test_receiver_is_connected_to_checkin_created_signal(self):
        sync_receivers, _async_receivers = checkin_created._live_receivers(CheckIn)

        self.assertIn(handle_new_checkin, sync_receivers)

    def test_receiver_accepts_signal_payload_without_error(self):
        checkin = CheckIn(mood_level=3, energy_level=3, sleep_hours=Decimal("7.5"))

        handle_new_checkin(sender=CheckIn, checkin=checkin)


# ---------------------------------------------------------------------------
# 핵심 요구사항: management command와 API가 실제로 같은 함수를 타는지 증명
# ---------------------------------------------------------------------------


class SharedRetrainFunctionTests(TestCase):
    def test_view_and_command_reference_the_identical_function_object(self):
        # views.py는 `from .services import retrain_user_model`로 가져오므로
        # 두 이름이 실제로 같은 함수 객체를 가리키는지(로직이 갈라지지 않았는지) 직접 확인한다.
        self.assertIs(ml_views.retrain_user_model, ml_services.retrain_user_model)

    def test_management_command_invokes_retrain_user_model(self):
        user = User.objects.create_user(
            email="cmd@piuda.com", password="sturdy-passw0rd", nickname="커맨드유저"
        )
        CheckIn.objects.create(
            user=user,
            date=timezone.localdate(),
            mood_level=3,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=convert_mood_level_to_score(3),
        )

        with patch("ml_models.services.retrain_user_model") as mock_retrain:
            call_command("retrain_model")

        mock_retrain.assert_called_once_with(user)

    def test_retrain_view_invokes_retrain_user_model(self):
        user = User.objects.create_user(
            email="apiview@piuda.com", password="sturdy-passw0rd", nickname="API유저"
        )
        client_headers = auth_headers_for(user)

        with patch("ml_models.views.retrain_user_model") as mock_retrain:
            mock_retrain.return_value = ModelState(
                user=user, last_trained_at=timezone.now(), checkins_used_count=0, blend_weight=0
            )
            from rest_framework.test import APIClient

            client = APIClient()
            client.credentials(**client_headers)
            client.post(reverse("ml-model-retrain"))

        mock_retrain.assert_called_once_with(user)


# ---------------------------------------------------------------------------
# services.py
# ---------------------------------------------------------------------------


class RetrainUserModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="retrain@piuda.com", password="sturdy-passw0rd", nickname="재학습유저"
        )

    def test_creates_state_with_correct_blend_weight(self):
        for i in range(3):
            d = timezone.localdate() - timedelta(days=i)
            CheckIn.objects.create(
                user=self.user,
                date=d,
                mood_level=3,
                energy_level=3,
                sleep_hours=Decimal("7.5"),
                mood_score=convert_mood_level_to_score(3),
            )

        state = retrain_user_model(self.user)

        self.assertEqual(state.checkins_used_count, 3)
        self.assertEqual(state.blend_weight, Decimal("0.6"))  # 3/5
        self.assertIsNotNone(state.last_trained_at)

    def test_is_idempotent_upsert_not_duplicate_rows(self):
        retrain_user_model(self.user)
        retrain_user_model(self.user)

        self.assertEqual(ModelState.objects.filter(user=self.user).count(), 1)

    def test_deletes_only_future_cached_predictions(self):
        today = timezone.localdate()
        yesterday_pred = DailyPrediction.objects.create(
            user=self.user,
            date=today - timedelta(days=1),
            cold_score=Decimal("10"),
            blend_weight=Decimal("0"),
            final_score=Decimal("10"),
        )
        today_pred = DailyPrediction.objects.create(
            user=self.user,
            date=today,
            cold_score=Decimal("10"),
            blend_weight=Decimal("0"),
            final_score=Decimal("10"),
        )
        DailyPrediction.objects.create(
            user=self.user,
            date=today + timedelta(days=1),
            cold_score=Decimal("10"),
            blend_weight=Decimal("0"),
            final_score=Decimal("10"),
        )

        retrain_user_model(self.user)

        self.assertTrue(DailyPrediction.objects.filter(pk=yesterday_pred.pk).exists())
        self.assertTrue(DailyPrediction.objects.filter(pk=today_pred.pk).exists())
        self.assertFalse(
            DailyPrediction.objects.filter(user=self.user, date=today + timedelta(days=1)).exists()
        )


class NightlyRetrainSelectionTests(TestCase):
    def test_users_with_checkins_today_excludes_users_without_todays_checkin(self):
        user_with_checkin = User.objects.create_user(
            email="today@piuda.com", password="sturdy-passw0rd", nickname="오늘체크인"
        )
        user_without_checkin = User.objects.create_user(
            email="yesterday@piuda.com", password="sturdy-passw0rd", nickname="어제체크인"
        )
        CheckIn.objects.create(
            user=user_with_checkin,
            date=timezone.localdate(),
            mood_level=4,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=convert_mood_level_to_score(4),
        )
        CheckIn.objects.create(
            user=user_without_checkin,
            date=timezone.localdate() - timedelta(days=1),
            mood_level=4,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=convert_mood_level_to_score(4),
        )

        candidates = list(users_with_checkins_today())

        self.assertIn(user_with_checkin, candidates)
        self.assertNotIn(user_without_checkin, candidates)

    def test_run_nightly_retrain_only_creates_state_for_todays_checkin_users(self):
        user_with_checkin = User.objects.create_user(
            email="today2@piuda.com", password="sturdy-passw0rd", nickname="오늘"
        )
        user_without_checkin = User.objects.create_user(
            email="never@piuda.com", password="sturdy-passw0rd", nickname="없음"
        )
        CheckIn.objects.create(
            user=user_with_checkin,
            date=timezone.localdate(),
            mood_level=5,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=convert_mood_level_to_score(5),
        )

        run_nightly_retrain()

        self.assertTrue(ModelState.objects.filter(user=user_with_checkin).exists())
        self.assertFalse(ModelState.objects.filter(user=user_without_checkin).exists())


# ---------------------------------------------------------------------------
# views.py
# ---------------------------------------------------------------------------


class ModelStatusAndRetrainViewTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="status@piuda.com", password="sturdy-passw0rd", nickname="상태유저"
        )
        self.client.credentials(**auth_headers_for(self.user))

    def test_status_requires_authentication(self):
        self.client.credentials()
        response = self.client.get(reverse("ml-model-status"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_status_returns_default_zero_state_for_new_user(self):
        response = self.client.get(reverse("ml-model-status"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["last_trained_at"])
        self.assertEqual(response.data["checkins_used_count"], 0)
        self.assertEqual(Decimal(response.data["blend_weight"]), Decimal("0"))
        self.assertEqual(Decimal(response.data["cold_ratio"]), Decimal("1"))
        self.assertEqual(Decimal(response.data["warm_ratio"]), Decimal("0"))

    def test_retrain_requires_authentication(self):
        self.client.credentials()
        response = self.client.post(reverse("ml-model-retrain"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_retrain_then_status_reflect_updated_state(self):
        for i in range(2):
            CheckIn.objects.create(
                user=self.user,
                date=timezone.localdate() - timedelta(days=i),
                mood_level=4,
                energy_level=3,
                sleep_hours=Decimal("7.5"),
                mood_score=convert_mood_level_to_score(4),
            )

        retrain_response = self.client.post(reverse("ml-model-retrain"))
        self.assertEqual(retrain_response.status_code, status.HTTP_200_OK)
        self.assertEqual(retrain_response.data["checkins_used_count"], 2)
        self.assertEqual(Decimal(retrain_response.data["blend_weight"]), Decimal("0.4"))

        status_response = self.client.get(reverse("ml-model-status"))
        self.assertEqual(status_response.data["checkins_used_count"], 2)
        self.assertIsNotNone(status_response.data["last_trained_at"])
