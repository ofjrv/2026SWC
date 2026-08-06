from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal

from . import features

_FACTOR_LABELS = {
    "weather": "날씨",
    "schedule": "일정",
    "sleep": "수면",
    "day_of_week": "요일",
    "voice_event": "돌발 이벤트",
}

# 각 요인이 "긍정적으로/부정적으로" 작용했을 때 자연스럽게 이어붙일 수 있는 절.
# 예측이라는 서비스 특성상 확정적 서술("~했어요") 대신 가능성을 열어두는 어미("~수 있어요")를
# 붙일 수 있도록 관형형 어미(-ㄹ/을)까지만 담아둔다.
# "weather"의 부정적 절은 흐림/더위/추위/비 중 실제 원인에 따라 달라지므로 아래
# _NEGATIVE_WEATHER_CLAUSES에서 별도로 고르고, 이 dict에는 넣지 않는다.
_POSITIVE_CLAUSES = {
    "weather": "맑고 좋은 날씨 덕분에 기분이 좋아질",
    "schedule": "일정이 여유로워서 마음이 편안할",
    "sleep": "푹 잔 덕분에 컨디션이 좋을",
    "day_of_week": "오늘 요일 덕분에 기분이 괜찮을",
    "voice_event": "최근 좋은 일이 있었는지 기분에 좋은 영향을 줬을",
}

_NEGATIVE_CLAUSES = {
    "schedule": "일정이 빡빡해서 조금 지칠",
    "sleep": "잠이 부족해서 컨디션에 영향이 있을",
    "day_of_week": "오늘 요일이 기분에 살짝 영향을 줄",
    "voice_event": "최근 힘들었던 일의 여운이 아직 남아있을",
}

# weather가 부정적으로 작용할 때, classify_weather_subfactor(weather)의 결과별 절.
# cloud_score/temp_comfort_score 중 실제로 더 나빴던 쪽(흐림/더위/추위/비)에 맞춰 문구를 고른다.
_NEGATIVE_WEATHER_CLAUSES = {
    "rain": "비 소식 때문에 기분이 살짝 가라앉을",
    "hot": "더운 날씨 때문에 컨디션이 처질",
    "cold": "쌀쌀한 날씨 때문에 몸이 움츠러들",
    "cloudy": "흐린 날씨 때문에 기분이 살짝 가라앉을",
}

NEGLIGIBLE_THRESHOLD = Decimal("1")  # 이 %미만은 문단에서 아예 언급하지 않음


@dataclass
class ExplanationContext:
    final_score: Decimal
    cold_score: Decimal
    warm_score: Decimal | None
    blend_weight: Decimal
    voice_offset: Decimal
    contributions: dict
    weather: object = None  # weather.models.DailyWeather 인스턴스(또는 None) — 날씨 하위 요인 판별용


class ExplanationGenerator(ABC):
    """예측 근거를 자연어로 설명하는 인터페이스. 실제 LLM 연동 시 이 클래스를 구현하는 새 generator만 추가하면 된다."""

    @abstractmethod
    def generate(self, context: ExplanationContext) -> str:
        raise NotImplementedError


class TemplateExplanationGenerator(ExplanationGenerator):
    """실제 LLM 호출 전 임시 구현(템플릿 기반). 추후 실제 LLM API 호출로 교체 예정.

    영향이 큰 순서로 최대 2개 요인만 골라 한 문단으로 자연스럽게 엮는다(다정한 친구 말투).
    영향이 미미한(절대값 1% 미만) 요인은 언급하지 않는다.
    """

    def generate(self, context: ExplanationContext) -> str:
        contributions = {
            key: Decimal(str(value)) for key, value in context.contributions.items()
        }
        significant = {
            key: value
            for key, value in contributions.items()
            if abs(value) >= NEGLIGIBLE_THRESHOLD
        }

        if not significant:
            return "오늘은 특별히 두드러진 요인 없이 무난하게 흘러갈 수 있는 하루예요."

        ranked = sorted(significant.items(), key=lambda kv: abs(kv[1]), reverse=True)[:2]

        top_factor, top_value = ranked[0]
        top_label = _FACTOR_LABELS.get(top_factor, top_factor)
        top_clause = self._clause(top_factor, top_value, context.weather)

        if len(ranked) == 1:
            return f"오늘은 {top_label}의 영향이 컸던 하루예요. {top_clause} 수 있어요."

        second_factor, second_value = ranked[1]
        second_clause = self._clause(second_factor, second_value, context.weather)

        same_direction = (top_value > 0) == (second_value > 0)
        if same_direction:
            first_ending = "고"
            connector = "게다가" if second_value > 0 else "거기에"
        else:
            first_ending = "지만"
            connector = "다행히" if second_value > 0 else "다만"

        return (
            f"오늘은 {top_label}의 영향이 컸던 하루예요. "
            f"{top_clause} 수 있{first_ending}, {connector} {second_clause} 수도 있어요."
        )

    def _clause(self, factor: str, value: Decimal, weather) -> str:
        if factor == "weather" and value <= 0:
            subfactor = features.classify_weather_subfactor(weather)
            return _NEGATIVE_WEATHER_CLAUSES.get(subfactor, _NEGATIVE_WEATHER_CLAUSES["cloudy"])
        label = _FACTOR_LABELS.get(factor, factor)
        clauses = _POSITIVE_CLAUSES if value > 0 else _NEGATIVE_CLAUSES
        return clauses.get(factor, f"{label} 요인이 기분에 영향을 줄")


def get_explanation_generator() -> ExplanationGenerator:
    return TemplateExplanationGenerator()
