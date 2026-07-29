from datetime import datetime

from django.utils import timezone

from . import oauth
from .models import GoogleCalendarToken, Schedule


class GoogleNotConnectedError(Exception):
    pass


def sync_google_schedules(user, start_date, end_date) -> list[Schedule]:
    try:
        token = user.google_calendar_token
    except GoogleCalendarToken.DoesNotExist:
        raise GoogleNotConnectedError("Google Calendar가 연동되어 있지 않습니다.")

    events = oauth.fetch_calendar_events(token, start_date, end_date)

    synced = []
    for event in events:
        start_at = _parse_event_datetime(event.get("start"))
        end_at = _parse_event_datetime(event.get("end"))
        if start_at is None or end_at is None:
            continue

        schedule, _ = Schedule.objects.update_or_create(
            user=user,
            google_event_id=event["id"],
            defaults={
                "title": event.get("summary") or "(제목 없음)",
                "start_at": start_at,
                "end_at": end_at,
                "source": Schedule.Source.GOOGLE,
            },
        )
        synced.append(schedule)

    return synced


def _parse_event_datetime(value):
    if not value:
        return None

    raw = value.get("dateTime") or value.get("date")
    if raw is None:
        return None

    parsed = datetime.fromisoformat(raw)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_default_timezone())
    return parsed
