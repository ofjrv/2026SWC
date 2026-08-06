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


# 자가진단 날씨 문항("날씨가 흐릴 때")의 민감도 하나를, 실제로는 "흐림"과 "더위/추위" 두 세부 요인에
# 의도적으로 반영하기 위한 서브스코어 분리. 자가진단 응답 스키마(문항 문구/필드)는 그대로다 —
# weight_weather 값 자체는 하나뿐이고, 이 값이 곱해지는 대상인 weather_feature의 "내부 계산"만 나눈다.
COMFORT_TEMP_LOW = Decimal("18")  # 이 온도(섭씨) 이상이면 쾌적 구간 시작
COMFORT_TEMP_HIGH = Decimal("24")  # 이 온도까지는 쾌적 구간(둘 사이는 항상 100점)
COMFORT_DEVIATION_SPAN = Decimal("15")  # 쾌적 구간 경계에서 이 도(°C)만큼 벗어나면 0점에 수렴
WORSE_SUBSCORE_WEIGHT = Decimal("0.75")  # cloud_score/temp_comfort_score 중 더 나쁜 쪽에 주는 가중치


def get_cloud_score(weather) -> Decimal:
    """구름량 기반 '맑음' 점수: 100=구름 한 점 없이 맑음, 0=하늘이 완전히 흐림.
    weather 또는 cloud_cover_percent가 없으면 중립값(50)."""
    if weather is None or weather.cloud_cover_percent is None:
        return Decimal("50")
    return clamp_0_100(Decimal("100") - weather.cloud_cover_percent)


def get_temp_comfort_score(weather) -> Decimal:
    """기온 쾌적도 점수: COMFORT_TEMP_LOW~HIGH(18~24도) 사이면 100(가장 쾌적),
    그 범위를 벗어나 너무 덥거나 추울수록 0에 가까워진다(더움/추움 모두 반영, 편도 아님).
    weather 또는 temperature_avg가 없으면 중립값(50)."""
    if weather is None or weather.temperature_avg is None:
        return Decimal("50")
    temp = weather.temperature_avg
    if COMFORT_TEMP_LOW <= temp <= COMFORT_TEMP_HIGH:
        return Decimal("100")
    deviation = (temp - COMFORT_TEMP_HIGH) if temp > COMFORT_TEMP_HIGH else (COMFORT_TEMP_LOW - temp)
    return clamp_0_100(Decimal("100") - deviation / COMFORT_DEVIATION_SPAN * Decimal("100"))


def get_weather_subscores(weather) -> tuple[Decimal, Decimal]:
    """(cloud_score, temp_comfort_score) 튜플. presentation.py 등에서 tip/설명 문구가
    "흐려서"인지 "더워서/추워서"인지 판별할 때 이 둘을 직접 비교해서 쓴다."""
    return get_cloud_score(weather), get_temp_comfort_score(weather)


def combine_weather_subscores(cloud_score: Decimal, temp_comfort_score: Decimal) -> Decimal:
    """두 서브스코어를 하나의 weather_feature(0~100, 100=좋음)로 합친다.

    단순 평균이면 한쪽이 극단적으로 나쁠 때(예: 맑지만 폭염) 평균에 묻혀 전체 점수가
    과도하게 좋게 나올 수 있다. 그래서 평균 대신 "더 나쁜 쪽"에 더 큰 가중치(0.75)를 줘서,
    어느 한 요인이라도 심하게 나쁘면 그 영향이 충분히 드러나게 하되(min처럼 완전히 묻히지는 않고),
    다른 요인이 좋으면 약간은 완화되도록(순수 min보다는 덜 가혹하게) 한다.
    """
    worse = min(cloud_score, temp_comfort_score)
    better = max(cloud_score, temp_comfort_score)
    return clamp_0_100(worse * WORSE_SUBSCORE_WEIGHT + better * (Decimal("1") - WORSE_SUBSCORE_WEIGHT))


def classify_weather_subfactor(weather) -> str | None:
    """weather가 dominant negative factor일 때 실제 원인을 "rain"/"hot"/"cold"/"cloudy" 중
    하나로 분류. weather 정보가 아예 없으면 None(호출부에서 기본 문구로 폴백).

    비(precipitation)는 체감상 가장 즉각적이라 cloud/temp 서브스코어 비교보다 우선한다.
    비가 아니면 cloud_score와 temp_comfort_score 중 더 낮은(나쁜) 쪽으로 원인을 판별하고,
    기온 쪽이 원인이면 쾌적 구간(COMFORT_TEMP_LOW~HIGH) 대비 더운지/추운지로 다시 나눈다.
    presentation.py(tip/comment)와 explanation.py(통합 설명 문단)가 공통으로 이 판정을 쓴다.
    """
    if weather is None:
        return None
    if weather.precipitation_mm and weather.precipitation_mm > 0:
        return "rain"

    cloud_score, temp_comfort_score = get_weather_subscores(weather)
    if temp_comfort_score < cloud_score and weather.temperature_avg is not None:
        if weather.temperature_avg > COMFORT_TEMP_HIGH:
            return "hot"
        if weather.temperature_avg < COMFORT_TEMP_LOW:
            return "cold"
    return "cloudy"


def get_weather_feature_from_weather(weather) -> Decimal:
    """DailyWeather 인스턴스(또는 None)로부터 최종 weather_feature를 계산.

    자가진단의 weight_weather는 '날씨가 흐릴 때'라는 부정적 트리거의 민감도이므로,
    cold_score가 가중 평균으로 계산되어도 방향이 맞도록 반전된 "좋음" 방향 점수를 반환한다.
    구름/기온 정보가 둘 다 있을 때만 combine_weather_subscores로 합치고, 한쪽만 있으면
    그 하나만 쓰고(기존 cloud-only 동작과 호환), 둘 다 없으면 중립값(50).
    """
    if weather is None:
        return Decimal("50")
    has_cloud = weather.cloud_cover_percent is not None
    has_temp = weather.temperature_avg is not None
    if has_cloud and has_temp:
        return combine_weather_subscores(get_cloud_score(weather), get_temp_comfort_score(weather))
    if has_cloud:
        return get_cloud_score(weather)
    if has_temp:
        return get_temp_comfort_score(weather)
    return Decimal("50")


def get_weather_feature_live(target_date, region=None) -> Decimal:
    """당일(예측 대상일) 날씨의 weather_feature. 캐시에 없으면 외부 API를 호출(cache-or-fetch)한다."""
    weather = get_daily_weather_live(target_date, region=region)
    return get_weather_feature_from_weather(weather)


def get_weather_feature_cached(target_date, region=None) -> Decimal | None:
    """과거(학습용) 날씨 feature. get_weather_feature_live와 동일한 계산이되, 캐시에 아예 없는
    날짜는 None(학습 중 외부 API 호출 방지 — 이 날짜는 학습 데이터에서 제외됨)."""
    from django.conf import settings

    region = region or settings.WEATHER_DEFAULT_REGION
    weather = DailyWeather.objects.filter(date=target_date, region=region).first()
    if weather is None:
        return None
    return get_weather_feature_from_weather(weather)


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
