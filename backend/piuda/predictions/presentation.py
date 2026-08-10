from decimal import Decimal

from . import features

NEGLIGIBLE_CONTRIBUTION_THRESHOLD = Decimal("1")  # 이 %미만은 "거의 영향 없음"으로 취급
STRONG_CONTRIBUTION_THRESHOLD = Decimal("30")  # 이 %이상은 "영향 큼"으로 취급

CLOUDY_THRESHOLD = Decimal("70")  # cloud_cover_percent가 이 이상이면 "흐림"
CLEAR_THRESHOLD = Decimal("30")  # cloud_cover_percent가 이 이하면 "맑음" (그 사이는 "구름 조금")

SCHEDULE_FREE_THRESHOLD = Decimal("70")  # 여유도(feature) 점수가 이 이상이면 "여유"
SCHEDULE_PACKED_THRESHOLD = Decimal("30")  # 이 이하면 "빡빡함" (그 사이는 "보통")

_WEEKDAY_LABELS = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]


def score_to_mood_level(final_score) -> str:
    score = Decimal(str(final_score))
    if score < 20:
        return "매우 안좋음"
    if score < 40:
        return "안좋음"
    if score < 60:
        return "보통"
    if score < 80:
        return "좋음"
    return "매우 좋음"


_CHECKIN_MOOD_LEVEL_LABELS = {
    1: "매우 안좋음",
    2: "안좋음",
    3: "보통",
    4: "좋음",
    5: "매우 좋음",
}


def checkin_mood_level_to_label(mood_level) -> str:
    """checkins.CheckIn.mood_level(1~5 discrete)을 score_to_mood_level과 동일한 5단계
    라벨로 변환. 체크인 값은 이미 이 5단계와 1:1로 대응돼 있어 점수 환산 없이 매핑 테이블만 쓴다."""
    return _CHECKIN_MOOD_LEVEL_LABELS[int(mood_level)]


def _is_rainy(weather) -> bool:
    return weather is not None and weather.precipitation_mm and weather.precipitation_mm > 0


def _is_hot(weather) -> bool:
    return (
        weather is not None
        and weather.temperature_avg is not None
        and weather.temperature_avg >= 30
    )


def contribution_to_impact_label(value) -> str:
    """요인별 기여도(부호 있는 %, 방향 무관) 절대값을 3단계 영향도 라벨로 변환."""
    magnitude = abs(Decimal(str(value)))
    if magnitude < NEGLIGIBLE_CONTRIBUTION_THRESHOLD:
        return "영향 적음"
    if magnitude < STRONG_CONTRIBUTION_THRESHOLD:
        return "보통"
    return "영향 큼"


def weather_to_condition_label(weather) -> str:
    """사람이 읽는 날씨 condition 텍스트. DailyWeather에 condition 텍스트 필드가 없어
    precipitation_mm/temperature_avg/cloud_cover_percent 수치로부터 만든다."""
    if weather is None:
        return "정보 없음"
    if _is_rainy(weather):
        return "비"
    if _is_hot(weather):
        return "더움"
    cloud = weather.cloud_cover_percent
    if cloud is None:
        return "정보 없음"
    if cloud >= CLOUDY_THRESHOLD:
        return "흐림"
    if cloud <= CLEAR_THRESHOLD:
        return "맑음"
    return "구름 조금"


def schedule_density_to_label(feature_value) -> str:
    """get_schedule_density_feature의 여유도 점수(100=여유, 0=빡빡함)를 라벨로 변환."""
    value = Decimal(str(feature_value))
    if value >= SCHEDULE_FREE_THRESHOLD:
        return "여유"
    if value <= SCHEDULE_PACKED_THRESHOLD:
        return "빡빡함"
    return "보통"


def day_of_week_to_label(target_date) -> str:
    weekday = target_date.weekday()  # 0=월요일 ... 6=일요일
    day_type = "주말" if weekday >= 5 else "평일"
    return f"{_WEEKDAY_LABELS[weekday]} · {day_type}"


def _dominant_negative_factor(contributions: dict) -> str | None:
    """가장 부정적으로(최종 점수를 깎는 방향으로) 크게 기여한 요인. 없으면 None."""
    parsed = {key: Decimal(str(value)) for key, value in contributions.items()}
    negative = {
        key: value for key, value in parsed.items() if value <= -NEGLIGIBLE_CONTRIBUTION_THRESHOLD
    }
    if not negative:
        return None
    return min(negative, key=lambda key: negative[key])


def generate_comment(contributions: dict, weather=None) -> str:
    """카드 본문에 들어갈 공감형 코멘트(서술형). 버튼 문구(generate_action)와는 분리된 필드."""
    dominant_factor = _dominant_negative_factor(contributions)

    if dominant_factor == "weather":
        subfactor = features.classify_weather_subfactor(weather)
        if subfactor == "rain":
            return "비 소식 때문에 기분이 살짝 가라앉을 수 있어요."
        if subfactor == "hot":
            return "더운 날씨 때문에 컨디션이 처질 수 있어요."
        if subfactor == "cold":
            return "쌀쌀한 날씨 때문에 몸이 움츠러들 수 있어요."
        return "흐린 날씨 영향으로 기분이 다소 가라앉을 수 있어요."

    if dominant_factor == "schedule":
        return "빡빡한 일정 때문에 조금 지칠 수 있어요."

    if dominant_factor == "sleep":
        return "잠이 부족해서 컨디션에 영향이 있을 수 있어요."

    if dominant_factor == "day_of_week":
        return "오늘따라 유독 힘들게 느껴질 수 있는 요일이에요."

    if dominant_factor == "voice_event":
        return "최근 힘들었던 일의 여운이 아직 남아있을 수 있어요."

    return "오늘은 특별히 무리 없이 편안하게 보낼 수 있는 하루예요."


def generate_action(contributions: dict, weather=None) -> str:
    """버튼에 들어갈 짧은 행동 제안 문구. 코멘트(generate_comment)와는 분리된 필드."""
    dominant_factor = _dominant_negative_factor(contributions)

    if dominant_factor == "weather":
        subfactor = features.classify_weather_subfactor(weather)
        if subfactor == "rain":
            return "따뜻한 차 한 잔은 어때요"
        if subfactor == "hot":
            return "물 자주 마시는 거 잊지 마세요"
        if subfactor == "cold":
            return "따뜻하게 챙겨 입는 거 잊지 마세요"
        return "잠깐이라도 기분 전환할 시간을 가져보는 건 어때요"

    if dominant_factor == "schedule":
        return "중간에 잠깐 숨 돌릴 시간 챙겨보는 건 어때요"

    if dominant_factor == "sleep":
        return "평소보다 일찍 쉬어보는 건 어때요"

    if dominant_factor == "day_of_week":
        return "스스로를 다독여주는 시간 가져보세요"

    if dominant_factor == "voice_event":
        return "잠시 숨 고르고 스스로를 다독여주세요"

    return "오늘도 평온한 하루 보내세요"
