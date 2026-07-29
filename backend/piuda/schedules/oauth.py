from datetime import timezone as dt_timezone

from django.conf import settings
from django.core import signing
from django.utils import timezone
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from .models import GoogleCalendarToken

STATE_SALT = "schedules.google-oauth-state"
TOKEN_URI = "https://oauth2.googleapis.com/token"


class GoogleOAuthError(Exception):
    pass


def _build_flow(state=None):
    if not settings.GOOGLE_OAUTH_CLIENT_ID or not settings.GOOGLE_OAUTH_CLIENT_SECRET:
        raise GoogleOAuthError("Google OAuth 클라이언트 설정이 없습니다.")

    return Flow.from_client_config(
        {
            "web": {
                "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
                "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": TOKEN_URI,
                "redirect_uris": [settings.GOOGLE_OAUTH_REDIRECT_URI],
            }
        },
        scopes=[settings.GOOGLE_OAUTH_SCOPES],
        state=state,
        redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI,
        autogenerate_code_verifier=False,
    )


def build_authorization_url(user) -> str:
    state = signing.dumps({"user_id": user.id}, salt=STATE_SALT)
    flow = _build_flow()
    authorization_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=state,
    )
    return authorization_url


def resolve_user_id_from_state(state: str) -> int:
    try:
        payload = signing.loads(state, salt=STATE_SALT, max_age=600)
    except signing.BadSignature as exc:
        raise GoogleOAuthError("유효하지 않은 state 값입니다.") from exc
    return payload["user_id"]


def _to_aware_utc(expiry):
    """DB(Django, USE_TZ=True) 저장용: naive datetime -> aware UTC datetime."""
    if expiry and timezone.is_naive(expiry):
        return timezone.make_aware(expiry, dt_timezone.utc)
    return expiry


def _to_naive_utc(expiry):
    """google-auth Credentials용: aware datetime -> naive UTC datetime.
    google-auth 내부 비교 로직(_helpers.utcnow())은 항상 naive UTC를 기준으로 하므로,
    aware datetime을 그대로 넘기면 TypeError가 발생한다."""
    if expiry and timezone.is_aware(expiry):
        return timezone.make_naive(expiry, dt_timezone.utc)
    return expiry


def exchange_code_for_token(user, code: str, state: str) -> GoogleCalendarToken:
    flow = _build_flow(state=state)

    try:
        flow.fetch_token(code=code)
    except Exception as exc:
        raise GoogleOAuthError(f"토큰 교환에 실패했습니다: {exc}") from exc

    credentials = flow.credentials
    # DB에는 aware datetime으로 저장 (Django 컨벤션)
    expiry = _to_aware_utc(credentials.expiry)

    token, _ = GoogleCalendarToken.objects.update_or_create(
        user=user,
        defaults={
            "access_token": credentials.token,
            "refresh_token": credentials.refresh_token or "",
            "token_expiry": expiry,
            "scope": " ".join(credentials.scopes or []),
        },
    )
    return token


def get_valid_credentials(token: GoogleCalendarToken) -> Credentials:
    credentials = Credentials(
        token=token.access_token,
        refresh_token=token.refresh_token,
        token_uri=TOKEN_URI,
        client_id=settings.GOOGLE_OAUTH_CLIENT_ID,
        client_secret=settings.GOOGLE_OAUTH_CLIENT_SECRET,
        scopes=[settings.GOOGLE_OAUTH_SCOPES],
    )
    # google-auth 라이브러리는 naive UTC datetime을 기대하므로 변환해서 넣는다
    credentials.expiry = _to_naive_utc(token.token_expiry)

    if credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(GoogleAuthRequest())
        except Exception as exc:
            raise GoogleOAuthError(f"토큰 갱신에 실패했습니다: {exc}") from exc

        token.access_token = credentials.token
        # refresh 후 credentials.expiry는 naive이므로, DB 저장 전 다시 aware로 변환
        token.token_expiry = _to_aware_utc(credentials.expiry)
        token.save(update_fields=["access_token", "token_expiry", "updated_at"])

    return credentials


def fetch_calendar_events(token: GoogleCalendarToken, start_date, end_date) -> list[dict]:
    credentials = get_valid_credentials(token)

    try:
        service = build("calendar", "v3", credentials=credentials, cache_discovery=False)
        response = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=f"{start_date.isoformat()}T00:00:00Z",
                timeMax=f"{end_date.isoformat()}T23:59:59Z",
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
    except Exception as exc:
        raise GoogleOAuthError(f"Google Calendar 조회에 실패했습니다: {exc}") from exc

    return response.get("items", [])