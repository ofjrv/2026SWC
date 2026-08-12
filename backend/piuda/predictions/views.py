import calendar
from datetime import date

from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from checkins.models import CheckIn

from . import presentation
from .features import get_daily_weather_live, get_schedule_density_feature
from .models import DailyPrediction
from .serializers import (
    DailyPredictionSerializer,
    DailyQuerySerializer,
    MonthlyPredictionEntrySerializer,
    MonthlyQuerySerializer,
)
from .services import get_or_calculate_prediction


class MonthlyPredictionView(APIView):
    """캘린더 메인 화면용. 예측은 사용자가 daily 화면에서 "예측하기"를 눌러야만 생성되므로,
    이 뷰는 절대 즉석 계산/저장을 하지 않고 이미 DailyPrediction으로 저장된 날짜만 반환한다.
    아직 예측이 생성되지 않은 날짜는 응답 배열에서 아예 빠진다(플래그가 아니라 누락으로 표현).

    과거 날짜 중 실제 체크인이 있는 날은 예측이 아니라 체크인의 실제 기분으로 표시해야 하므로,
    날짜별 우선순위는 checkin > prediction > (둘 다 없으면) 응답에서 제외 순이다."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        query = MonthlyQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        year = query.validated_data["year"]
        month = query.validated_data["month"]

        _, days_in_month = calendar.monthrange(year, month)
        start_date = date(year, month, 1)
        end_date = date(year, month, days_in_month)

        predictions_by_date = {
            prediction.date: prediction
            for prediction in DailyPrediction.objects.filter(
                user=request.user, date__range=(start_date, end_date)
            )
        }
        checkins_by_date = {
            checkin.date: checkin
            for checkin in CheckIn.objects.filter(
                user=request.user, date__range=(start_date, end_date)
            )
        }

        entries = []
        for day in sorted(set(predictions_by_date) | set(checkins_by_date)):
            checkin = checkins_by_date.get(day)
            if checkin is not None:
                entries.append(
                    {
                        "date": day,
                        "mood_level": presentation.checkin_mood_level_to_label(checkin.mood_level),
                        "source": "checkin",
                        "final_score": None,
                    }
                )
                continue

            prediction = predictions_by_date[day]
            entries.append(
                {
                    "date": day,
                    "mood_level": presentation.score_to_mood_level(prediction.final_score),
                    "source": "prediction",
                    "final_score": prediction.final_score,
                }
            )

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
        checkin = CheckIn.objects.filter(user=request.user, date=target_date).first()

        return Response(
            {
                # "오늘의 기분 예측" 카드가 그대로 사용하는 프론트 노출용 필드
                "date": raw["date"],
                "mood_level": presentation.score_to_mood_level(prediction.final_score),
                # daily는 "예측 vs 실제 비교" 화면이라 monthly와 달리 체크인으로 덮어쓰지 않고
                # 예측(mood_level)과 실제(actual.mood_level)를 별도 필드로 함께 내려준다.
                "actual": {
                    "mood_level": (
                        presentation.checkin_mood_level_to_label(checkin.mood_level)
                        if checkin
                        else None
                    ),
                },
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
                        # 그날 체크인의 실측 수면시간(CheckIn.sleep_hours)을 우선 쓰고,
                        # 체크인이 없거나 값이 비어 있으면 프로필 baseline으로 fallback한다.
                        "label": (
                            f"{checkin.sleep_hours}시간"
                            if checkin is not None and checkin.sleep_hours is not None
                            else (
                                f"{request.user.sleep_hours_baseline}시간"
                                if request.user.sleep_hours_baseline is not None
                                else "정보 없음"
                            )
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
