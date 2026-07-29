import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User

from .analysis import EmotionAnalysisResult, VoiceFeatures, WhisperLibrosaAnalyzer, calculate_impact
from .models import VoiceEvent

TEST_MEDIA_ROOT = tempfile.mkdtemp()


def auth_headers_for(user):
    refresh = RefreshToken.for_user(user)
    return {"HTTP_AUTHORIZATION": f"Bearer {refresh.access_token}"}


def fake_analysis_result(intensity=80.0):
    return EmotionAnalysisResult(
        transcript="오늘 너무 힘들었어요",
        features=VoiceFeatures(pitch_mean=180.0, speech_rate=120.0, energy_mean=0.05),
        intensity=intensity,
    )


class DecayImpactTests(TestCase):
    def test_impact_at_t0_equals_full_intensity(self):
        self.assertEqual(calculate_impact(80, 0), 80)

    def test_impact_at_half_max_days_is_halved(self):
        self.assertEqual(calculate_impact(80, 1), 40)

    def test_impact_at_max_days_is_zero(self):
        self.assertEqual(calculate_impact(80, 2), 0)

    def test_impact_beyond_max_days_is_clamped_to_zero(self):
        self.assertEqual(calculate_impact(80, 5), 0)

    def test_zero_intensity_has_no_impact_regardless_of_t(self):
        self.assertEqual(calculate_impact(0, 0), 0)

    def test_custom_max_days(self):
        self.assertEqual(calculate_impact(100, 3, max_days=4), 25)


class IntensityComputationTests(TestCase):
    def test_compute_intensity_scales_with_pitch_and_energy(self):
        analyzer = WhisperLibrosaAnalyzer(whisper_model=MagicMock())

        low = analyzer._compute_intensity(
            VoiceFeatures(pitch_mean=0, speech_rate=100, energy_mean=0)
        )
        high = analyzer._compute_intensity(
            VoiceFeatures(pitch_mean=300, speech_rate=100, energy_mean=0.1)
        )

        self.assertEqual(low, 0.0)
        self.assertEqual(high, 100.0)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class VoiceEventUploadTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(
            email="voice@piuda.com", password="sturdy-passw0rd", nickname="음성유저"
        )
        self.client.credentials(**auth_headers_for(self.user))
        self.url = reverse("voice-event-list-create")

    def _upload(self):
        audio = SimpleUploadedFile("test.wav", b"fake-audio-bytes", content_type="audio/wav")
        return self.client.post(self.url, {"audio_file": audio}, format="multipart")

    @patch("voice_events.services.recalculate_for_dates")
    @patch("voice_events.services.get_analyzer")
    def test_upload_creates_voice_event_with_analysis_result(
        self, mock_get_analyzer, mock_recalculate
    ):
        mock_analyzer = MagicMock()
        mock_analyzer.analyze.return_value = fake_analysis_result(intensity=80.0)
        mock_get_analyzer.return_value = mock_analyzer

        response = self._upload()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["intensity"], "80.00")
        self.assertEqual(response.data["transcript"], "오늘 너무 힘들었어요")
        event = VoiceEvent.objects.get()
        self.assertEqual(event.pitch_mean, 180.0)
        self.assertEqual(event.speech_rate, 120.0)
        self.assertEqual(event.energy_mean, 0.05)
        mock_analyzer.analyze.assert_called_once()

    @patch("voice_events.services.recalculate_for_dates")
    @patch("voice_events.services.get_analyzer")
    def test_upload_triggers_prediction_recalculation_for_d_and_d1(
        self, mock_get_analyzer, mock_recalculate
    ):
        mock_analyzer = MagicMock()
        mock_analyzer.analyze.return_value = fake_analysis_result()
        mock_get_analyzer.return_value = mock_analyzer

        response = self._upload()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        today = timezone.localdate()
        mock_recalculate.assert_called_once_with(
            user=self.user, dates=[today, today + timedelta(days=1)]
        )

    def test_upload_requires_authentication(self):
        self.client.credentials()

        response = self._upload()

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_upload_requires_audio_file(self):
        response = self.client.post(self.url, {}, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class VoiceEventListDetailTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(
            email="listdetail@piuda.com", password="sturdy-passw0rd", nickname="목록유저"
        )
        self.other_user = User.objects.create_user(
            email="other-voice@piuda.com", password="sturdy-passw0rd", nickname="타인"
        )
        self.client.credentials(**auth_headers_for(self.user))
        self.list_url = reverse("voice-event-list-create")

    def _create_event(self, user, event_date, intensity):
        return VoiceEvent.objects.create(
            user=user,
            audio_file=SimpleUploadedFile("e.wav", b"x"),
            event_date=event_date,
            intensity=Decimal(str(intensity)),
        )

    def test_list_requires_start_and_end_date(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_only_returns_own_events(self):
        self._create_event(self.user, "2026-07-10", 80)
        self._create_event(self.other_user, "2026-07-10", 50)

        response = self.client.get(
            self.list_url, {"start_date": "2026-07-01", "end_date": "2026-07-31"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["intensity"], "80.00")

    def test_detail_remaining_offset_at_t0_equals_intensity(self):
        event = self._create_event(self.user, timezone.localdate(), 80)

        response = self.client.get(reverse("voice-event-detail", args=[event.id]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["remaining_offset"], 80.0)

    def test_detail_remaining_offset_decays_after_one_day(self):
        event = self._create_event(self.user, timezone.localdate() - timedelta(days=1), 80)

        response = self.client.get(reverse("voice-event-detail", args=[event.id]))

        self.assertEqual(response.data["remaining_offset"], 40.0)

    def test_detail_remaining_offset_zero_after_max_days(self):
        event = self._create_event(self.user, timezone.localdate() - timedelta(days=2), 80)

        response = self.client.get(reverse("voice-event-detail", args=[event.id]))

        self.assertEqual(response.data["remaining_offset"], 0.0)

    def test_detail_of_other_users_event_returns_404(self):
        event = self._create_event(self.other_user, "2026-07-10", 50)

        response = self.client.get(reverse("voice-event-detail", args=[event.id]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
