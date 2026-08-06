from datetime import date as date_type
from datetime import datetime, timedelta
from datetime import time as time_type
from decimal import Decimal

from django.utils import timezone

from checkins.models import CheckIn
from schedules.models import Schedule
from voice_events.models import VoiceEvent
from weather.models import DailyWeather
from weather.services import WeatherProviderError, get_or_fetch_daily_weather

from .scoring import clamp_0_100


def get_daily_weather_live(target_date, region=None) -> DailyWeather | None:
    """tip/요인별 설명 생성을 위한 원본 날씨 데이터 조회. 캐시에 없으면 외부 API 호출, 실패 시 None."""
    try:
        return get_or_fetch_daily_weather(target_date, region=region)
    except WeatherProviderError:
        return None


def get_weather_feature_live(target_date, region=None) -> Decimal:
    """당일(예측 대상일) 날씨의 '쾌청도' feature: 100=맑음/좋음, 0=매우 흐림/나쁨.

    자가진단의 weight_weather는 '날씨가 흐릴 때'라는 부정적 트리거의 민감도이므로,
    cold_score가 가중 평균으로 계산되어도 방향이 맞도록 cloud_cover_percent(높을수록 흐림)를 반전해서 반환한다.
    캐시에 없으면 외부 API를 호출(cache-or-fetch)한다.
    """
    weather = get_daily_weather_live(target_date, region=region)
    if weather is None or weather.cloud_cover_percent is None:
        return Decimal("50")  # 데이터 없음/외부 API 실패 시 중립값(50)으로 대체해 전체 계산이 죽지 않게 함
    return clamp_0_100(Decimal("100") - weather.cloud_cover_percent)


def get_weather_feature_cached(target_date, region=None) -> Decimal | None:
    """과거(학습용) 날씨 feature. get_weather_feature_live와 동일하게 반전 적용. 캐시에 없으면 None(학습 중 외부 API 호출 방지)."""
    from django.conf import settings

    region = region or settings.WEATHER_DEFAULT_REGION
    weather = DailyWeather.objects.filter(date=target_date, region=region).first()
    if weather is None or weather.cloud_cover_percent is None:
        return None
    return clamp_0_100(Decimal("100") - weather.cloud_cover_percent)


def get_schedule_density_feature(user, target_date) -> Decimal:
    """그날의 '여유도' feature: 100=완전히 여유로움(일정 없음), 0=하루 종일 꽉 참.

    자가진단의 weight_schedule은 '일정이 너무 많을 때'라는 부정적 트리거의 민감도이므로,
    실제 일정 밀도(높을수록 빡빡함)를 반전해서 반환한다.
    """
    day_start = timezone.make_aware(datetime.combine(target_date, time_type.min))
    day_end = timezone.make_aware(datetime.combine(target_date, time_type.max))

    schedules = Schedule.objects.filter(user=user, start_at__lt=day_end, end_at__gt=day_start)

    total_seconds = 0.0
    for schedule in schedules:
        overlap_start = max(schedule.start_at, day_start)
        overlap_end = min(schedule.end_at, day_end)
        if overlap_end > overlap_start:
            total_seconds += (overlap_end - overlap_start).total_seconds()

    total_hours = Decimal(str(total_seconds / 3600))
    density = clamp_0_100(total_hours / Decimal("8") * Decimal("100"))
    return Decimal("100") - density


def _sleep_hours_to_feature(sleep_hours) -> Decimal:
    """실수면시간(hours)을 평균(8시간) 대비 부족한 정도의 0~100 위험도로 환산."""
    if sleep_hours is None:
        return Decimal("0")
    deficit = Decimal("8") - Decimal(str(sleep_hours))
    return clamp_0_100(deficit / Decimal("8") * Decimal("100"))


def get_sleep_feature(user) -> Decimal:
    """라이브 예측(오늘) 시점의 수면 feature.

    예측 대상일은 아직 그날의 실제 체크인이 존재하지 않으므로(체크인이 곧 예측 대상 그 자체이기 때문)
    sleep_hours_baseline(자가진단 시 1회 입력된 값)을 대체값으로 사용한다.
    학습 데이터(get_training_rows)는 이미 지난 체크인이라 실제 sleep_hours를 알 수 있으므로 이 함수를 쓰지 않는다.
    """
    return _sleep_hours_to_feature(user.sleep_hours_baseline)


def get_day_of_week_feature(target_date) -> int:
    return target_date.weekday()  # 0=월요일 ... 6=일요일


def get_voice_offset_inputs(user, target_date, max_days=2) -> list[tuple[float, date_type]]:
    window_start = target_date - timedelta(days=max_days)
    events = VoiceEvent.objects.filter(
        user=user, event_date__gte=window_start, event_date__lte=target_date
    )
    return [(float(event.intensity), event.event_date) for event in events]


def get_training_rows(user) -> list[tuple[tuple[float, float, float, int], float]]:
    """웜스타트 LinearRegression 학습용 (feature, target) 목록.

    과거 날씨가 캐시에 없는 날짜는 학습 데이터에서 제외한다(학습 중 외부 API 재호출 방지).
    """
    rows = []
    for checkin in CheckIn.objects.filter(user=user).order_by("date"):
        weather_feature = get_weather_feature_cached(checkin.date)
        if weather_feature is None:
            continue

        schedule_feature = get_schedule_density_feature(user, checkin.date)
        sleep_feature = _sleep_hours_to_feature(checkin.sleep_hours)
        day_of_week = get_day_of_week_feature(checkin.date)

        features = (
            float(weather_feature),
            float(schedule_feature),
            float(sleep_feature),
            day_of_week,
        )
        rows.append((features, float(checkin.mood_score)))
    return rows
