from dataclasses import dataclass
from decimal import Decimal

from checkins.models import CheckIn

from . import features
from .explanation import ExplanationContext, get_explanation_generator
from .models import DailyPrediction
from .scoring import (
    blend_scores,
    calculate_total_voice_offset,
    clamp_0_100,
    cold_contribution_terms,
    compute_cold_score,
    decompose_contributions,
    fit_warm_start_model,
    predict_warm_score,
    warm_weighted_terms,
)


@dataclass
class PredictionResult:
    cold_score: Decimal
    warm_score: Decimal | None
    blend_weight: Decimal
    voice_offset: Decimal
    final_score: Decimal
    contributions: dict
    explanation: str


def calculate_prediction_for_date(user, target_date) -> PredictionResult:
    weather = features.get_daily_weather_live(target_date)
    weather_feature = features.get_weather_feature_from_weather(weather)
    schedule_feature = features.get_schedule_density_feature(user, target_date)
    sleep_feature = features.get_sleep_feature(user)
    day_of_week = features.get_day_of_week_feature(target_date)
    warm_features = (
        float(weather_feature),
        float(schedule_feature),
        float(sleep_feature),
        day_of_week,
    )

    cold_score = compute_cold_score(
        user.weight_weather, user.weight_schedule, weather_feature, schedule_feature
    )
    cold_terms = cold_contribution_terms(
        user.weight_weather, user.weight_schedule, weather_feature, schedule_feature
    )

    checkin_count = CheckIn.objects.filter(user=user).count()
    training_rows = features.get_training_rows(user)
    model = fit_warm_start_model(training_rows)
    warm_score = predict_warm_score(model, warm_features)
    warm_terms = warm_weighted_terms(model, warm_features)

    blended, w = blend_scores(cold_score, warm_score, checkin_count)

    voice_offset_inputs = features.get_voice_offset_inputs(user, target_date)
    voice_offset = calculate_total_voice_offset(voice_offset_inputs, target_date)

    final_score = clamp_0_100(blended + voice_offset)

    contributions = decompose_contributions(cold_terms, warm_terms, w, voice_offset)

    explanation = get_explanation_generator().generate(
        ExplanationContext(
            final_score=final_score,
            cold_score=cold_score,
            warm_score=warm_score,
            blend_weight=w,
            voice_offset=voice_offset,
            contributions=contributions,
            weather=weather,
        )
    )

    return PredictionResult(
        cold_score=cold_score,
        warm_score=warm_score,
        blend_weight=w,
        voice_offset=voice_offset,
        final_score=final_score,
        contributions={key: str(value) for key, value in contributions.items()},
        explanation=explanation,
    )


def _calculate_and_store(user, target_date) -> DailyPrediction:
    result = calculate_prediction_for_date(user, target_date)
    prediction, _created = DailyPrediction.objects.update_or_create(
        user=user,
        date=target_date,
        defaults={
            "cold_score": result.cold_score,
            "warm_score": result.warm_score,
            "blend_weight": result.blend_weight,
            "voice_offset": result.voice_offset,
            "final_score": result.final_score,
            "contributions": result.contributions,
            "explanation": result.explanation,
        },
    )
    return prediction


def get_or_calculate_prediction(user, target_date) -> DailyPrediction:
    existing = DailyPrediction.objects.filter(user=user, date=target_date).first()
    if existing:
        return existing
    return _calculate_and_store(user, target_date)


def recalculate_for_dates(user, primary_date, secondary_dates=()) -> list[DailyPrediction]:
    """voice_events 저장 직후 D(primary_date)/D+1(secondary_dates) 재계산 연결점.

    primary_date(D)는 "예측하기" 버튼으로 이미 생성됐다고 간주하는 날짜라 기존처럼 없어도 생성한다.
    secondary_dates(D+1 등)는 감쇠 영향만 받는 날짜라, "예측은 버튼을 눌러야만 생성된다"는 원칙에 따라
    이미 저장된 예측이 있을 때만 갱신하고 없으면 새로 만들지 않고 건너뛴다.
    """
    results = [_calculate_and_store(user, primary_date)]
    for target_date in secondary_dates:
        if DailyPrediction.objects.filter(user=user, date=target_date).exists():
            results.append(_calculate_and_store(user, target_date))
    return results
