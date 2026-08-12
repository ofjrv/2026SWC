from datetime import timedelta
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User

from .models import GoogleCalendarToken, Schedule
from .oauth import GoogleOAuthError
from django.test import override_settings


def auth_headers_for(user):
    refresh = RefreshToken.for_user(user)
    return {"HTTP_AUTHORIZATION": f"Bearer {refresh.access_token}"}


class ManualScheduleFlowTests(APITestCase):
    """Google 연동 없이 자체 입력만으로 CRUD 전체가 동작하는지 확인.

    이 클래스는 GoogleCalendarToken을 전혀 만들지 않고 oauth 모듈도 건드리지 않는다.
    """

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@piuda.com", password="sturdy-passw0rd", nickname="소유자"
        )
        self.other_user = User.objects.create_user(
            email="other@piuda.com", password="sturdy-passw0rd", nickname="타인"
        )
        self.client.credentials(**auth_headers_for(self.user))
        self.list_url = reverse("schedule-list-create")

    def _create_schedule(self, **overrides):
        payload = {
            "title": "회의",
            "start_at": "2026-07-10T09:00:00+09:00",
            "end_at": "2026-07-10T10:00:00+09:00",
        }
        payload.update(overrides)
        return self.client.post(self.list_url, payload)

    def test_full_crud_lifecycle_without_google_connection(self):
        create_response = self._create_schedule()
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["source"], Schedule.Source.MANUAL)
        schedule_id = create_response.data["id"]

        list_response = self.client.get(
            self.list_url, {"start_date": "2026-07-01", "end_date": "2026-07-31"}
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 1)

        detail_url = reverse("schedule-detail", args=[schedule_id])
        detail_response = self.client.get(detail_url)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["title"], "회의")

        update_response = self.client.patch(detail_url, {"title": "회의 수정됨"})
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["title"], "회의 수정됨")

        delete_response = self.client.delete(detail_url)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Schedule.objects.filter(id=schedule_id).exists())

    def test_list_requires_start_and_end_date(self):
        self._create_schedule()

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_only_returns_own_schedules(self):
        self._create_schedule()
        Schedule.objects.create(
            user=self.other_user,
            title="남의 일정",
            start_at=timezone.make_aware(timezone.datetime(2026, 7, 15, 9, 0)),
            end_at=timezone.make_aware(timezone.datetime(2026, 7, 15, 10, 0)),
        )

        response = self.client.get(
            self.list_url, {"start_date": "2026-07-01", "end_date": "2026-07-31"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title"], "회의")

    def test_detail_of_other_users_schedule_returns_404(self):
        other_schedule = Schedule.objects.create(
            user=self.other_user,
            title="남의 일정",
            start_at=timezone.make_aware(timezone.datetime(2026, 7, 15, 9, 0)),
            end_at=timezone.make_aware(timezone.datetime(2026, 7, 15, 10, 0)),
        )

        response = self.client.get(reverse("schedule-detail", args=[other_schedule.id]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_start_at_after_end_at_rejected(self):
        response = self._create_schedule(
            start_at="2026-07-10T10:00:00+09:00", end_at="2026-07-10T09:00:00+09:00"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_endpoints_require_authentication(self):
        self.client.credentials()

        list_response = self.client.get(
            self.list_url, {"start_date": "2026-07-01", "end_date": "2026-07-31"}
        )
        create_response = self._create_schedule()

        self.assertEqual(list_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(create_response.status_code, status.HTTP_401_UNAUTHORIZED)


class GoogleSourcedScheduleProtectionTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="owner2@piuda.com", password="sturdy-passw0rd", nickname="소유자2"
        )
        self.client.credentials(**auth_headers_for(self.user))
        self.schedule = Schedule.objects.create(
            user=self.user,
            title="구글에서 동기화됨",
            start_at=timezone.make_aware(timezone.datetime(2026, 7, 20, 9, 0)),
            end_at=timezone.make_aware(timezone.datetime(2026, 7, 20, 10, 0)),
            source=Schedule.Source.GOOGLE,
            google_event_id="evt-1",
        )
        self.detail_url = reverse("schedule-detail", args=[self.schedule.id])

    def test_google_sourced_schedule_cannot_be_updated(self):
        response = self.client.patch(self.detail_url, {"title": "수정 시도"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.title, "구글에서 동기화됨")

    def test_google_sourced_schedule_cannot_be_deleted(self):
        response = self.client.delete(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Schedule.objects.filter(id=self.schedule.id).exists())


class GoogleOAuthConnectCallbackTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="oauth@piuda.com", password="sturdy-passw0rd", nickname="OAuth유저"
        )
        self.connect_url = reverse("schedule-google-connect")
        self.callback_url = reverse("schedule-google-callback")

    def test_connect_requires_authentication(self):
        response = self.client.get(self.connect_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="", GOOGLE_OAUTH_CLIENT_SECRET="")
    def test_connect_without_client_config_returns_400(self):
        self.client.credentials(**auth_headers_for(self.user))

        response = self.client.get(self.connect_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("schedules.oauth.build_authorization_url")
    def test_connect_returns_authorization_url_as_json(self, mock_build_url):
        # 프론트가 window.location.href로 직접 호출하지 않고 fetch(Authorization 헤더 포함)로
        # 부르므로, 302 리다이렉트가 아니라 JSON { "url": ... }으로 응답해야 한다.
        mock_build_url.return_value = "https://accounts.google.com/fake-consent-url"
        self.client.credentials(**auth_headers_for(self.user))

        response = self.client.get(self.connect_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["url"], "https://accounts.google.com/fake-consent-url")

    def test_callback_missing_code_redirects_with_failure_flag(self):
        response = self.client.get(self.callback_url)

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("google_connected=0", response.url)

    @patch("schedules.oauth.resolve_user_id_from_state")
    def test_callback_invalid_state_redirects_with_failure_flag(self, mock_resolve):
        mock_resolve.side_effect = GoogleOAuthError("bad state")

        response = self.client.get(self.callback_url, {"code": "abc", "state": "bad"})

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("google_connected=0", response.url)

    @patch("schedules.views.services.sync_google_schedules")
    @patch("schedules.oauth.exchange_code_for_token")
    @patch("schedules.oauth.resolve_user_id_from_state")
    def test_callback_success_stores_token_and_redirects_with_success_flag(
        self, mock_resolve, mock_exchange, mock_sync
    ):
        mock_resolve.return_value = self.user.id
        mock_exchange.return_value = GoogleCalendarToken(user=self.user, access_token="tok")

        response = self.client.get(self.callback_url, {"code": "abc", "state": "good"})

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("google_connected=1", response.url)
        mock_exchange.assert_called_once_with(self.user, code="abc", state="good")

    @patch("schedules.views.services.sync_google_schedules")
    @patch("schedules.oauth.exchange_code_for_token")
    @patch("schedules.oauth.resolve_user_id_from_state")
    def test_callback_success_triggers_initial_90_day_sync(
        self, mock_resolve, mock_exchange, mock_sync
    ):
        mock_resolve.return_value = self.user.id
        mock_exchange.return_value = GoogleCalendarToken(user=self.user, access_token="tok")
        today = timezone.localdate()

        self.client.get(self.callback_url, {"code": "abc", "state": "good"})

        mock_sync.assert_called_once_with(self.user, today, today + timedelta(days=90))

    @patch("schedules.views.services.sync_google_schedules")
    @patch("schedules.oauth.exchange_code_for_token")
    @patch("schedules.oauth.resolve_user_id_from_state")
    def test_callback_still_redirects_success_when_initial_sync_fails(
        self, mock_resolve, mock_exchange, mock_sync
    ):
        # 토큰 저장까지는 성공했으므로, 최초 동기화 실패가 연동 자체를 실패로 만들면 안 된다.
        mock_resolve.return_value = self.user.id
        mock_exchange.return_value = GoogleCalendarToken(user=self.user, access_token="tok")
        mock_sync.side_effect = GoogleOAuthError("Google Calendar 조회에 실패했습니다")

        response = self.client.get(self.callback_url, {"code": "abc", "state": "good"})

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("google_connected=1", response.url)

    @patch("schedules.views.services.sync_google_schedules")
    @patch("schedules.oauth.resolve_user_id_from_state")
    def test_callback_failure_does_not_trigger_sync(self, mock_resolve, mock_sync):
        mock_resolve.side_effect = GoogleOAuthError("bad state")

        response = self.client.get(self.callback_url, {"code": "abc", "state": "bad"})

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("google_connected=0", response.url)
        mock_sync.assert_not_called()

    @patch("schedules.views.services.sync_google_schedules")
    def test_callback_missing_params_does_not_trigger_sync(self, mock_sync):
        response = self.client.get(self.callback_url)

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("google_connected=0", response.url)
        mock_sync.assert_not_called()


class GoogleConnectionStatusTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="status@piuda.com", password="sturdy-passw0rd", nickname="상태유저"
        )
        self.status_url = reverse("schedule-google-status")

    def test_status_requires_authentication(self):
        response = self.client.get(self.status_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_status_false_when_not_connected(self):
        self.client.credentials(**auth_headers_for(self.user))

        response = self.client.get(self.status_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"connected": False})

    def test_status_true_when_connected(self):
        GoogleCalendarToken.objects.create(
            user=self.user,
            access_token="fake-access",
            refresh_token="fake-refresh",
            token_expiry=timezone.now() + timedelta(hours=1),
        )
        self.client.credentials(**auth_headers_for(self.user))

        response = self.client.get(self.status_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"connected": True})

    def test_status_only_reflects_own_connection(self):
        other_user = User.objects.create_user(
            email="status-other@piuda.com", password="sturdy-passw0rd", nickname="다른유저"
        )
        GoogleCalendarToken.objects.create(
            user=other_user,
            access_token="fake-access",
            refresh_token="fake-refresh",
            token_expiry=timezone.now() + timedelta(hours=1),
        )
        self.client.credentials(**auth_headers_for(self.user))

        response = self.client.get(self.status_url)

        self.assertEqual(response.data, {"connected": False})


class ScheduleSyncTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="sync@piuda.com", password="sturdy-passw0rd", nickname="동기화유저"
        )
        self.sync_url = reverse("schedule-sync")

    def test_sync_requires_authentication(self):
        response = self.client.get(self.sync_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_sync_without_google_connection_returns_400(self):
        self.client.credentials(**auth_headers_for(self.user))

        response = self.client.get(self.sync_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("연동", response.data["error"]["message"])

    def _connect_google(self):
        return GoogleCalendarToken.objects.create(
            user=self.user,
            access_token="fake-access",
            refresh_token="fake-refresh",
            token_expiry=timezone.now() + timedelta(hours=1),
        )

    @patch("schedules.oauth.fetch_calendar_events")
    def test_sync_creates_schedules_from_google_events(self, mock_fetch_events):
        self._connect_google()
        mock_fetch_events.return_value = [
            {
                "id": "evt-1",
                "summary": "구글 회의",
                "start": {"dateTime": "2026-07-10T09:00:00+09:00"},
                "end": {"dateTime": "2026-07-10T10:00:00+09:00"},
            }
        ]
        self.client.credentials(**auth_headers_for(self.user))

        response = self.client.get(
            self.sync_url, {"start_date": "2026-07-01", "end_date": "2026-07-31"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Schedule.objects.count(), 1)
        schedule = Schedule.objects.get(google_event_id="evt-1")
        self.assertEqual(schedule.source, Schedule.Source.GOOGLE)
        self.assertEqual(schedule.title, "구글 회의")

    @patch("schedules.oauth.fetch_calendar_events")
    def test_sync_upserts_without_creating_duplicates(self, mock_fetch_events):
        self._connect_google()
        mock_fetch_events.return_value = [
            {
                "id": "evt-1",
                "summary": "구글 회의",
                "start": {"dateTime": "2026-07-10T09:00:00+09:00"},
                "end": {"dateTime": "2026-07-10T10:00:00+09:00"},
            }
        ]
        self.client.credentials(**auth_headers_for(self.user))
        params = {"start_date": "2026-07-01", "end_date": "2026-07-31"}

        self.client.get(self.sync_url, params)
        mock_fetch_events.return_value = [
            {
                "id": "evt-1",
                "summary": "구글 회의 (변경됨)",
                "start": {"dateTime": "2026-07-10T09:00:00+09:00"},
                "end": {"dateTime": "2026-07-10T10:00:00+09:00"},
            }
        ]
        second_response = self.client.get(self.sync_url, params)

        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(Schedule.objects.count(), 1)
        self.assertEqual(Schedule.objects.get(google_event_id="evt-1").title, "구글 회의 (변경됨)")

    @patch("schedules.oauth.fetch_calendar_events")
    def test_sync_provider_failure_returns_502(self, mock_fetch_events):
        self._connect_google()
        mock_fetch_events.side_effect = GoogleOAuthError("Google API 다운")
        self.client.credentials(**auth_headers_for(self.user))

        response = self.client.get(
            self.sync_url, {"start_date": "2026-07-01", "end_date": "2026-07-31"}
        )

        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
