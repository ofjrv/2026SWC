import calendar
from datetime import date

from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from . import presentation
from .features import get_daily_weather_live, get_schedule_density_feature
from .serializers import (
    DailyPredictionSerializer,
    DailyQuerySerializer,
    MonthlyPredictionEntrySerializer,
    MonthlyQuerySerializer,
)
from .services import get_or_calculate_prediction


class MonthlyPredictionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        query = MonthlyQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        year = query.validated_data["year"]
        month = query.validated_data["month"]

        _, days_in_month = calendar.monthrange(year, month)
        entries = []
        for day in range(1, days_in_month + 1):
            target_date = date(year, month, day)
            prediction = get_or_calculate_prediction(request.user, target_date)
            entries.append({"date": target_date, "final_score": prediction.final_score})

        return Response(MonthlyPredictionEntrySerializer(entries, many=True).data)


class DailyPredictionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        query = DailyQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        target_date = query.validated_data["date"]

        prediction = get_or_calculate_prediction(request.user, target_date)
        weather = get_daily_weather_live(target_date)
        raw = DailyPredictionSerializer(prediction).data
        contributions = raw["contributions"]
        schedule_feature = get_schedule_density_feature(request.user, target_date)

        return Response(
            {
                # "오늘의 기분 예측" 카드가 그대로 사용하는 프론트 노출용 필드
                "date": raw["date"],
                "mood_level": presentation.score_to_mood_level(prediction.final_score),
                "comment": presentation.generate_comment(contributions, weather),
                "action": presentation.generate_action(contributions, weather),
                "reasons": {
                    "weather": {
                        "label": presentation.weather_to_condition_label(weather),
                        "impact": presentation.contribution_to_impact_label(
                            contributions.get("weather", 0)
                        ),
                    },
                    "sleep": {
                        # TODO: 일별 실측 수면 기록 기능이 생기면 baseline 대신 그 값으로 교체할 것
                        "label": (
                            f"{request.user.sleep_hours_baseline}시간"
                            if request.user.sleep_hours_baseline is not None
                            else "정보 없음"
                        ),
                        "impact": presentation.contribution_to_impact_label(
                            contributions.get("sleep", 0)
                        ),
                    },
                    "schedule": {
                        "label": presentation.schedule_density_to_label(schedule_feature),
                        "impact": presentation.contribution_to_impact_label(
                            contributions.get("schedule", 0)
                        ),
                    },
                    "day_of_week": {
                        "label": presentation.day_of_week_to_label(target_date),
                        "impact": presentation.contribution_to_impact_label(
                            contributions.get("day_of_week", 0)
                        ),
                    },
                },
                "calculated_at": raw["calculated_at"],
                # 아래는 내부 디버깅/검증용 원본 수치이며 프론트가 사용하지 않음
                "debug": {
                    "cold_score": raw["cold_score"],
                    "warm_score": raw["warm_score"],
                    "blend_weight": raw["blend_weight"],
                    "voice_offset": raw["voice_offset"],
                    "final_score": raw["final_score"],
                    "contributions": raw["contributions"],
                },
            }
        )
