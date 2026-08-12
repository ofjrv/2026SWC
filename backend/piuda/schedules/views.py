from datetime import timedelta
import logging
import traceback

from django.conf import settings
from django.contrib.auth import get_user_model
from django.shortcuts import redirect
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from . import oauth, services
from .models import GoogleCalendarToken, Schedule
from .serializers import (
    DateRangeQuerySerializer,
    OptionalDateRangeQuerySerializer,
    ScheduleSerializer,
)

User = get_user_model()
logger = logging.getLogger(__name__)


class GoogleSyncFailed(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "Google Calendar 동기화에 실패했습니다."
    default_code = "google_sync_failed"


class ScheduleListCreateView(generics.ListCreateAPIView):
    serializer_class = ScheduleSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        query = DateRangeQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        return Schedule.objects.filter(
            user=self.request.user,
            start_at__date__lte=params["end_date"],
            end_at__date__gte=params["start_date"],
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user, source=Schedule.Source.MANUAL)


class ScheduleDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ScheduleSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Schedule.objects.filter(user=self.request.user)

    def _ensure_manual(self, instance):
        if instance.source != Schedule.Source.MANUAL:
            raise ValidationError("Google 연동 일정은 API로 수정/삭제할 수 없습니다.")

    def perform_update(self, serializer):
        self._ensure_manual(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._ensure_manual(instance)
        instance.delete()


class GoogleConnectView(APIView):
    """프론트가 window.location.href로 직접 이동하지 않고 fetch(Authorization 헤더 포함)로
    호출하는 엔드포인트라, 302 리다이렉트 대신 인증 URL을 JSON으로 반환한다. state 값은
    세션이 아니라 서명된 토큰(oauth.build_authorization_url 내부의 signing.dumps, user_id 포함)에
    실려 있어 별도 저장소가 필요 없다 — 콜백에서 서명 검증만으로 사용자를 식별한다(resolve_user_id_from_state).
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        try:
            authorization_url = oauth.build_authorization_url(request.user)
        except oauth.GoogleOAuthError as exc:
            raise ValidationError(str(exc))

        return Response({"url": authorization_url})


class GoogleConnectionStatusView(APIView):
    """캘린더 화면 등에서 Google 연동 여부만 가볍게 확인할 때 쓰는 엔드포인트.
    GoogleCalendarToken 필드는 조회만 하며 저장/갱신은 하지 않는다."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        connected = GoogleCalendarToken.objects.filter(user=request.user).exists()
        return Response({"connected": connected})


class GoogleCallbackView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, *args, **kwargs):
        frontend_url = settings.FRONTEND_BASE_URL.rstrip("/") + "/calendar"

        code = request.query_params.get("code")
        state = request.query_params.get("state")
        error = request.query_params.get("error")

        if error or not code or not state:
            logger.warning(
                "Google OAuth callback missing params: error=%s code=%s state=%s",
                error, bool(code), bool(state),
            )
            return redirect(f"{frontend_url}?google_connected=0")

        try:
            user_id = oauth.resolve_user_id_from_state(state)
            user = User.objects.get(pk=user_id)
            oauth.exchange_code_for_token(user, code=code, state=state)
        except (oauth.GoogleOAuthError, User.DoesNotExist) as exc:
            # TEMP DEBUG: 원인 확인 후 이 블록은 logger.exception 한 줄로 되돌리세요.
            print("=" * 60)
            print("Google OAuth callback failed:", repr(exc))
            traceback.print_exc()
            print("=" * 60)
            logger.exception("Google OAuth callback failed")
            return redirect(f"{frontend_url}?google_connected=0")

        # 토큰 저장은 이미 성공했으므로, 최초 동기화가 실패해도 연동 자체는 성공으로 처리한다.
        # (사용자는 이후 ScheduleSyncView(/sync/) 재호출로 복구 가능)
        start_date = timezone.localdate()
        end_date = start_date + timedelta(days=90)
        try:
            services.sync_google_schedules(user, start_date, end_date)
        except (services.GoogleNotConnectedError, oauth.GoogleOAuthError):
            logger.exception("Google Calendar 최초 동기화에 실패했습니다(연동 자체는 완료됨)")

        return redirect(f"{frontend_url}?google_connected=1")


class ScheduleSyncView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        query = OptionalDateRangeQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        start_date = params.get("start_date") or timezone.localdate()
        end_date = params.get("end_date") or start_date + timedelta(days=90)

        try:
            synced = services.sync_google_schedules(request.user, start_date, end_date)
        except services.GoogleNotConnectedError as exc:
            raise ValidationError(str(exc))
        except oauth.GoogleOAuthError as exc:
            raise GoogleSyncFailed(str(exc))

        return Response(ScheduleSerializer(synced, many=True).data)