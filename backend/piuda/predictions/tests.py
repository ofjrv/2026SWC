from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from checkins.models import CheckIn
from checkins.services import convert_mood_level_to_score
from schedules.models import Schedule
from voice_events.models import VoiceEvent
from weather.models import DailyWeather

from . import features
from .explanation import ExplanationContext, TemplateExplanationGenerator
from .models import DailyPrediction
from .presentation import (
    checkin_mood_level_to_label,
    contribution_to_impact_label,
    day_of_week_to_label,
    generate_action,
    generate_comment,
    schedule_density_to_label,
    score_to_mood_level,
    weather_to_condition_label,
)
from .scoring import (
    blend_scores,
    calculate_total_voice_offset,
    cold_contribution_terms,
    compute_cold_score,
    decompose_contributions,
    fit_warm_start_model,
    predict_warm_score,
    warm_weighted_terms,
)
from .services import calculate_prediction_for_date, get_or_calculate_prediction, recalculate_for_dates


def auth_headers_for(user):
    refresh = RefreshToken.for_user(user)
    return {"HTTP_AUTHORIZATION": f"Bearer {refresh.access_token}"}


# ---------------------------------------------------------------------------
# scoring.py: pure function unit tests (no DB required)
# ---------------------------------------------------------------------------


class ColdScoreFormulaTests(TestCase):
    def test_weighted_average_matches_hand_calculation(self):
        # (60*80 + 40*20) / (60+40) = (4800+800)/100 = 56.00
        score = compute_cold_score(Decimal("60"), Decimal("40"), Decimal("80"), Decimal("20"))
        self.assertEqual(score, Decimal("56"))

    def test_zero_weights_falls_back_to_equal_average(self):
        score = compute_cold_score(Decimal("0"), Decimal("0"), Decimal("80"), Decimal("20"))
        self.assertEqual(score, Decimal("50"))

    def test_score_stays_within_0_100_bounds(self):
        score = compute_cold_score(Decimal("100"), Decimal("100"), Decimal("100"), Decimal("100"))
        self.assertEqual(score, Decimal("100"))

        score_low = compute_cold_score(Decimal("50"), Decimal("50"), Decimal("0"), Decimal("0"))
        self.assertEqual(score_low, Decimal("0"))


class ColdContributionTermsTests(TestCase):
    """버그 수정: 가중치*feature 원시값이 아니라 중립값(50)에서의 편차를 사용해야 부호가 맞다."""

    def test_terms_sum_to_cold_score_deviation_from_neutral(self):
        terms = cold_contribution_terms(Decimal("60"), Decimal("40"), Decimal("80"), Decimal("20"))
        self.assertEqual(terms["weather"], Decimal("18"))  # 0.6*(80-50)
        self.assertEqual(terms["schedule"], Decimal("-12"))  # 0.4*(20-50)

        score = compute_cold_score(Decimal("60"), Decimal("40"), Decimal("80"), Decimal("20"))
        self.assertEqual(terms["weather"] + terms["schedule"], score - Decimal("50"))

    def test_feature_above_neutral_gives_positive_contribution(self):
        terms = cold_contribution_terms(Decimal("100"), Decimal("0"), Decimal("80"), Decimal("50"))
        self.assertGreater(terms["weather"], Decimal("0"))

    def test_feature_below_neutral_gives_negative_contribution(self):
        # feature=20(중립 50보다 훨씬 나쁨)인데도 예전 방식(weight*feature)이면 항상 양수였던 버그 케이스
        terms = cold_contribution_terms(Decimal("100"), Decimal("0"), Decimal("20"), Decimal("50"))
        self.assertLess(terms["weather"], Decimal("0"))

    def test_zero_weights_split_neutral_deviation_evenly(self):
        terms = cold_contribution_terms(Decimal("0"), Decimal("0"), Decimal("80"), Decimal("20"))
        self.assertEqual(terms["weather"], Decimal("15"))  # 0.5*(80-50)
        self.assertEqual(terms["schedule"], Decimal("-15"))  # 0.5*(20-50)


class WarmStartFormulaTests(TestCase):
    def test_no_training_rows_returns_no_model(self):
        model = fit_warm_start_model([])
        self.assertIsNone(model)
        self.assertIsNone(predict_warm_score(model, (50.0, 50.0, 50.0, 0)))

    def test_perfect_linear_relationship_is_recovered(self):
        # target = weather_feature exactly, other 3 dims held constant -> model should learn coef=[1,0,0,0]
        training_rows = [
            ((10.0, 0.0, 0.0, 0), 10.0),
            ((20.0, 0.0, 0.0, 0), 20.0),
            ((30.0, 0.0, 0.0, 0), 30.0),
            ((40.0, 0.0, 0.0, 0), 40.0),
            ((50.0, 0.0, 0.0, 0), 50.0),
        ]
        model = fit_warm_start_model(training_rows)
        self.assertIsNotNone(model)

        predicted = predict_warm_score(model, (70.0, 0.0, 0.0, 0))
        self.assertAlmostEqual(float(predicted), 70.0, places=1)

    def test_predicted_score_is_clamped_to_0_100(self):
        # target grows far beyond 100 as weather increases -> prediction for a large input must clamp to 100
        training_rows = [
            ((0.0, 0.0, 0.0, 0), 0.0),
            ((50.0, 0.0, 0.0, 0), 200.0),
        ]
        model = fit_warm_start_model(training_rows)
        predicted = predict_warm_score(model, (100.0, 0.0, 0.0, 0))
        self.assertEqual(predicted, Decimal("100"))


class WarmContributionTermsTests(TestCase):
    """버그 수정: coef*feature 원시값이 아니라 중립값에서의 편차를 사용해야 부호가 맞다."""

    def test_below_neutral_feature_gives_negative_term_even_with_positive_coef(self):
        # weather_feature가 클수록(좋을수록) mood가 높아지는 관계(coef 양수)를 학습시킨다
        training_rows = [
            ((0.0, 50.0, 50.0, 3), 0.0),
            ((100.0, 50.0, 50.0, 3), 100.0),
        ]
        model = fit_warm_start_model(training_rows)

        # feature=10은 중립(50)보다 훨씬 나쁨 -> coef*raw_feature는 양수(10*coef)지만,
        # coef*(feature-중립)은 음수여야 한다 (이게 버그가 있었던 지점)
        bad_terms = warm_weighted_terms(model, (10.0, 50.0, 50.0, 3))
        self.assertLess(bad_terms["weather"], Decimal("0"))

        good_terms = warm_weighted_terms(model, (90.0, 50.0, 50.0, 3))
        self.assertGreater(good_terms["weather"], Decimal("0"))

    def test_none_model_returns_all_zero(self):
        terms = warm_weighted_terms(None, (10.0, 50.0, 50.0, 3))
        self.assertEqual(set(terms.values()), {Decimal("0")})


class BlendFormulaTests(TestCase):
    def test_zero_checkins_uses_cold_score_only(self):
        blended, w = blend_scores(Decimal("70"), Decimal("30"), checkin_count=0)
        self.assertEqual(w, Decimal("0"))
        self.assertEqual(blended, Decimal("70"))

    def test_five_checkins_uses_warm_score_only(self):
        blended, w = blend_scores(Decimal("70"), Decimal("30"), checkin_count=5)
        self.assertEqual(w, Decimal("1"))
        self.assertEqual(blended, Decimal("30"))

    def test_partial_checkins_blend_proportionally(self):
        # w = 2/5 = 0.4 -> 70*0.6 + 30*0.4 = 42 + 12 = 54
        blended, w = blend_scores(Decimal("70"), Decimal("30"), checkin_count=2)
        self.assertEqual(w, Decimal("0.4"))
        self.assertEqual(blended, Decimal("54"))

    def test_checkin_count_beyond_five_is_capped_at_w_1(self):
        blended, w = blend_scores(Decimal("70"), Decimal("30"), checkin_count=11)
        self.assertEqual(w, Decimal("1"))
        self.assertEqual(blended, Decimal("30"))

    def test_none_warm_score_treated_as_zero(self):
        blended, w = blend_scores(Decimal("70"), None, checkin_count=2)
        self.assertEqual(w, Decimal("0.4"))
        self.assertEqual(blended, Decimal("70") * Decimal("0.6"))


class VoiceOffsetSumTests(TestCase):
    def test_sums_decayed_impact_of_each_event(self):
        target_date = date(2026, 7, 28)
        events = [
            (80.0, target_date),  # t=0 -> impact 80
            (100.0, target_date - timedelta(days=1)),  # t=1 -> impact 50
        ]
        total = calculate_total_voice_offset(events, target_date)
        self.assertEqual(total, Decimal("130"))

    def test_events_beyond_max_days_contribute_nothing(self):
        target_date = date(2026, 7, 28)
        events = [(100.0, target_date - timedelta(days=3))]
        total = calculate_total_voice_offset(events, target_date)
        self.assertEqual(total, Decimal("0"))

    def test_empty_events_returns_zero(self):
        self.assertEqual(calculate_total_voice_offset([], date(2026, 7, 28)), Decimal("0"))


class ContributionDecompositionTests(TestCase):
    def test_percentages_sum_to_100_in_absolute_value(self):
        cold_terms = {"weather": Decimal("30"), "schedule": Decimal("20")}
        warm_terms = {
            "weather": Decimal("10"),
            "schedule": Decimal("-5"),
            "sleep": Decimal("15"),
            "day_of_week": Decimal("2"),
        }
        contributions = decompose_contributions(
            cold_terms, warm_terms, w=Decimal("0.5"), voice_offset=Decimal("10")
        )
        total_abs = sum(abs(v) for v in contributions.values())
        self.assertAlmostEqual(float(total_abs), 100.0, places=1)

    def test_all_zero_inputs_do_not_raise_division_error(self):
        cold_terms = {"weather": Decimal("0"), "schedule": Decimal("0")}
        warm_terms = {
            "weather": Decimal("0"),
            "schedule": Decimal("0"),
            "sleep": Decimal("0"),
            "day_of_week": Decimal("0"),
        }
        contributions = decompose_contributions(
            cold_terms, warm_terms, w=Decimal("0"), voice_offset=Decimal("0")
        )
        self.assertEqual(set(contributions.values()), {Decimal("0.00")})


# ---------------------------------------------------------------------------
# explanation.py: 통합된 한 문단 설명
# ---------------------------------------------------------------------------


class ExplanationGeneratorTests(TestCase):
    def _context(self, weather_obj=None, **contributions):
        base = {
            "weather": Decimal("0"),
            "schedule": Decimal("0"),
            "sleep": Decimal("0"),
            "day_of_week": Decimal("0"),
            "voice_event": Decimal("0"),
        }
        base.update(contributions)
        return ExplanationContext(
            final_score=Decimal("50"),
            cold_score=Decimal("50"),
            warm_score=None,
            blend_weight=Decimal("0"),
            voice_offset=Decimal("0"),
            contributions=base,
            weather=weather_obj,
        )

    def _weather(self, **overrides):
        base = dict(
            date=date(2026, 7, 28),
            region="seoul",
            precipitation_mm=Decimal("0"),
            cloud_cover_percent=Decimal("20"),
            temperature_avg=Decimal("20"),
        )
        base.update(overrides)
        return DailyWeather(**base)

    def test_no_significant_factor_gives_generic_sentence(self):
        explanation = TemplateExplanationGenerator().generate(self._context())
        self.assertEqual(explanation, "오늘은 특별히 두드러진 요인 없이 무난하게 흘러갈 수 있는 하루예요.")

    def test_single_dominant_negative_factor_mentions_only_that_factor(self):
        explanation = TemplateExplanationGenerator().generate(
            self._context(voice_event=Decimal("-80.00"))
        )
        self.assertIn("돌발 이벤트", explanation)
        self.assertNotIn("날씨", explanation)

    def test_two_significant_factors_are_both_mentioned_in_order(self):
        explanation = TemplateExplanationGenerator().generate(
            self._context(weather=Decimal("-60.00"), schedule=Decimal("30.00"))
        )
        self.assertLess(explanation.index("날씨"), explanation.index("일정"))

    def test_negligible_factors_are_not_mentioned(self):
        explanation = TemplateExplanationGenerator().generate(
            self._context(weather=Decimal("-90.00"), schedule=Decimal("0.5"))
        )
        self.assertIn("날씨", explanation)
        self.assertNotIn("일정", explanation)

    def test_at_most_two_factors_are_mentioned(self):
        explanation = TemplateExplanationGenerator().generate(
            self._context(
                weather=Decimal("-40.00"),
                schedule=Decimal("30.00"),
                sleep=Decimal("20.00"),
                voice_event=Decimal("-10.00"),
            )
        )
        self.assertIn("날씨", explanation)
        self.assertIn("일정", explanation)
        self.assertNotIn("수면", explanation)
        self.assertNotIn("돌발 이벤트", explanation)

    def test_contrasting_directions_use_contrast_connector(self):
        # 대표 예시: 날씨는 나빴지만(부정) 일정은 여유로웠음(긍정) -> "다행히"로 자연스럽게 연결
        explanation = TemplateExplanationGenerator().generate(
            self._context(weather=Decimal("-60.00"), schedule=Decimal("30.00"))
        )
        self.assertIn("다행히", explanation)
        self.assertIn("날씨", explanation)
        self.assertIn("일정", explanation)

    def test_negative_weather_clause_blames_cloud_when_cloud_is_worse(self):
        weather = self._weather(cloud_cover_percent=Decimal("95"), temperature_avg=Decimal("20"))
        explanation = TemplateExplanationGenerator().generate(
            self._context(weather_obj=weather, weather=Decimal("-80.00"))
        )
        self.assertIn("흐린", explanation)
        self.assertNotIn("더운", explanation)

    def test_negative_weather_clause_blames_heat_when_heat_is_worse(self):
        weather = self._weather(cloud_cover_percent=Decimal("5"), temperature_avg=Decimal("35"))
        explanation = TemplateExplanationGenerator().generate(
            self._context(weather_obj=weather, weather=Decimal("-80.00"))
        )
        self.assertIn("더운", explanation)
        self.assertNotIn("흐린", explanation)

    def test_negative_weather_clause_blames_cold_when_cold_is_worse(self):
        weather = self._weather(cloud_cover_percent=Decimal("5"), temperature_avg=Decimal("-5"))
        explanation = TemplateExplanationGenerator().generate(
            self._context(weather_obj=weather, weather=Decimal("-80.00"))
        )
        self.assertIn("쌀쌀한", explanation)

    def test_negative_weather_clause_blames_rain_over_cloud_or_heat(self):
        weather = self._weather(
            precipitation_mm=Decimal("5"), cloud_cover_percent=Decimal("95"), temperature_avg=Decimal("35")
        )
        explanation = TemplateExplanationGenerator().generate(
            self._context(weather_obj=weather, weather=Decimal("-80.00"))
        )
        self.assertIn("비", explanation)
        self.assertNotIn("흐린", explanation)
        self.assertNotIn("더운", explanation)

    def test_positive_weather_clause_unaffected_by_subfactor_split(self):
        # 날씨가 긍정적으로 기여할 땐 기존처럼 일반적인 "맑고 좋은 날씨" 문구 그대로
        weather = self._weather(cloud_cover_percent=Decimal("5"), temperature_avg=Decimal("20"))
        explanation = TemplateExplanationGenerator().generate(
            self._context(weather_obj=weather, weather=Decimal("80.00"))
        )
        self.assertIn("좋아질", explanation)


# ---------------------------------------------------------------------------
# presentation.py: mood_level / tip
# ---------------------------------------------------------------------------


class MoodLevelBoundaryTests(TestCase):
    def test_boundary_values(self):
        self.assertEqual(score_to_mood_level(Decimal("0")), "매우 안좋음")
        self.assertEqual(score_to_mood_level(Decimal("20")), "안좋음")
        self.assertEqual(score_to_mood_level(Decimal("40")), "보통")
        self.assertEqual(score_to_mood_level(Decimal("60")), "좋음")
        self.assertEqual(score_to_mood_level(Decimal("80")), "매우 좋음")
        self.assertEqual(score_to_mood_level(Decimal("100")), "매우 좋음")

    def test_values_just_inside_each_band(self):
        self.assertEqual(score_to_mood_level(Decimal("19.99")), "매우 안좋음")
        self.assertEqual(score_to_mood_level(Decimal("39.99")), "안좋음")
        self.assertEqual(score_to_mood_level(Decimal("59.99")), "보통")
        self.assertEqual(score_to_mood_level(Decimal("79.99")), "좋음")
        self.assertEqual(score_to_mood_level(Decimal("99.99")), "매우 좋음")


class CheckinMoodLevelToLabelTests(TestCase):
    def test_matches_score_to_mood_level_label_set_in_order(self):
        labels = [checkin_mood_level_to_label(level) for level in range(1, 6)]
        self.assertEqual(labels, ["매우 안좋음", "안좋음", "보통", "좋음", "매우 좋음"])


class GenerateCommentAndActionTests(TestCase):
    def _weather(self, precipitation_mm=Decimal("0"), temperature_avg=Decimal("20")):
        return DailyWeather(
            date=date(2026, 7, 28),
            region="seoul",
            precipitation_mm=precipitation_mm,
            temperature_avg=temperature_avg,
        )

    def _contributions(self, **overrides):
        base = {
            "weather": Decimal("0"),
            "schedule": Decimal("0"),
            "sleep": Decimal("0"),
            "day_of_week": Decimal("0"),
            "voice_event": Decimal("0"),
        }
        base.update(overrides)
        return base

    def test_no_negative_factor_returns_generic_pleasant_comment_and_action(self):
        comment = generate_comment(self._contributions(), weather=self._weather())
        action = generate_action(self._contributions(), weather=self._weather())
        self.assertEqual(comment, "오늘은 특별히 무리 없이 편안하게 보낼 수 있는 하루예요.")
        self.assertEqual(action, "오늘도 평온한 하루 보내세요")

    def test_negligible_negative_values_do_not_trigger_specific_comment(self):
        comment = generate_comment(
            self._contributions(weather=Decimal("-0.5")), weather=self._weather()
        )
        self.assertEqual(comment, "오늘은 특별히 무리 없이 편안하게 보낼 수 있는 하루예요.")

    def test_rainy_weather_dominant_negative_gives_rain_comment_and_action(self):
        contributions = self._contributions(weather=Decimal("-40"))
        weather = self._weather(precipitation_mm=Decimal("5"))
        self.assertEqual(
            generate_comment(contributions, weather), "비 소식 때문에 기분이 살짝 가라앉을 수 있어요."
        )
        self.assertEqual(generate_action(contributions, weather), "따뜻한 차 한 잔은 어때요")

    def test_hot_weather_dominant_negative_gives_heat_comment_and_action(self):
        contributions = self._contributions(weather=Decimal("-40"))
        weather = self._weather(precipitation_mm=Decimal("0"), temperature_avg=Decimal("32"))
        self.assertEqual(
            generate_comment(contributions, weather), "더운 날씨 때문에 컨디션이 처질 수 있어요."
        )
        self.assertEqual(generate_action(contributions, weather), "물 자주 마시는 거 잊지 마세요")

    def test_cloudy_weather_without_rain_or_heat_gives_generic_weather_comment(self):
        comment = generate_comment(
            self._contributions(weather=Decimal("-40")),
            weather=self._weather(precipitation_mm=Decimal("0"), temperature_avg=Decimal("22")),
        )
        self.assertIn("흐린 날씨", comment)

    def test_schedule_dominant_negative_gives_schedule_comment_and_action(self):
        contributions = self._contributions(schedule=Decimal("-30"))
        self.assertEqual(generate_comment(contributions), "빡빡한 일정 때문에 조금 지칠 수 있어요.")
        self.assertEqual(
            generate_action(contributions), "중간에 잠깐 숨 돌릴 시간 챙겨보는 건 어때요"
        )

    def test_sleep_dominant_negative_gives_sleep_comment_and_action(self):
        contributions = self._contributions(sleep=Decimal("-30"))
        self.assertEqual(generate_comment(contributions), "잠이 부족해서 컨디션에 영향이 있을 수 있어요.")
        self.assertEqual(generate_action(contributions), "평소보다 일찍 쉬어보는 건 어때요")

    def test_most_negative_factor_wins_when_multiple_overlap(self):
        # sleep(-5)보다 schedule(-20)이 더 부정적이므로 schedule 코멘트/액션이 나와야 함
        contributions = self._contributions(sleep=Decimal("-5"), schedule=Decimal("-20"))
        self.assertEqual(generate_comment(contributions), "빡빡한 일정 때문에 조금 지칠 수 있어요.")
        self.assertEqual(
            generate_action(contributions), "중간에 잠깐 숨 돌릴 시간 챙겨보는 건 어때요"
        )

    def test_comment_has_no_question_form_but_action_does(self):
        # comment는 서술형, action은 제안형("~어때요")이라는 역할 분리를 명시적으로 검증
        contributions = self._contributions(weather=Decimal("-40"))
        weather = self._weather(precipitation_mm=Decimal("5"))
        self.assertNotIn("어때요", generate_comment(contributions, weather))
        self.assertIn("어때요", generate_action(contributions, weather))


class ContributionToImpactLabelTests(TestCase):
    def test_below_negligible_threshold_is_low_impact(self):
        self.assertEqual(contribution_to_impact_label(Decimal("0.5")), "영향 적음")
        self.assertEqual(contribution_to_impact_label(Decimal("-0.5")), "영향 적음")

    def test_between_thresholds_is_moderate(self):
        self.assertEqual(contribution_to_impact_label(Decimal("15")), "보통")
        self.assertEqual(contribution_to_impact_label(Decimal("-15")), "보통")

    def test_at_or_above_strong_threshold_is_high_impact(self):
        self.assertEqual(contribution_to_impact_label(Decimal("30")), "영향 큼")
        self.assertEqual(contribution_to_impact_label(Decimal("-93.36")), "영향 큼")

    def test_accepts_string_decimal_values(self):
        # DailyPrediction.contributions는 JSONField에 문자열로 저장되므로 문자열 입력도 지원해야 함
        self.assertEqual(contribution_to_impact_label("84.73"), "영향 큼")


class WeatherToConditionLabelTests(TestCase):
    def _weather(self, **overrides):
        base = {
            "date": date(2026, 7, 28),
            "region": "seoul",
            "precipitation_mm": Decimal("0"),
            "temperature_avg": Decimal("20"),
            "cloud_cover_percent": Decimal("50"),
        }
        base.update(overrides)
        return DailyWeather(**base)

    def test_none_weather_gives_no_info_label(self):
        self.assertEqual(weather_to_condition_label(None), "정보 없음")

    def test_rain_takes_priority(self):
        weather = self._weather(precipitation_mm=Decimal("5"), cloud_cover_percent=Decimal("10"))
        self.assertEqual(weather_to_condition_label(weather), "비")

    def test_hot_takes_priority_over_cloud_cover(self):
        weather = self._weather(temperature_avg=Decimal("32"), cloud_cover_percent=Decimal("10"))
        self.assertEqual(weather_to_condition_label(weather), "더움")

    def test_high_cloud_cover_gives_cloudy_label(self):
        weather = self._weather(cloud_cover_percent=Decimal("80"))
        self.assertEqual(weather_to_condition_label(weather), "흐림")

    def test_low_cloud_cover_gives_clear_label(self):
        weather = self._weather(cloud_cover_percent=Decimal("10"))
        self.assertEqual(weather_to_condition_label(weather), "맑음")

    def test_mid_cloud_cover_gives_partly_cloudy_label(self):
        weather = self._weather(cloud_cover_percent=Decimal("50"))
        self.assertEqual(weather_to_condition_label(weather), "구름 조금")

    def test_missing_cloud_cover_gives_no_info_label(self):
        weather = self._weather(cloud_cover_percent=None)
        self.assertEqual(weather_to_condition_label(weather), "정보 없음")


class ScheduleDensityToLabelTests(TestCase):
    def test_high_free_time_gives_free_label(self):
        self.assertEqual(schedule_density_to_label(Decimal("90")), "여유")

    def test_low_free_time_gives_packed_label(self):
        self.assertEqual(schedule_density_to_label(Decimal("10")), "빡빡함")

    def test_mid_free_time_gives_moderate_label(self):
        self.assertEqual(schedule_density_to_label(Decimal("50")), "보통")


class DayOfWeekToLabelTests(TestCase):
    def test_weekday_label(self):
        # 2026-07-28은 화요일
        self.assertEqual(day_of_week_to_label(date(2026, 7, 28)), "화요일 · 평일")

    def test_weekend_label(self):
        # 2026-08-01은 토요일
        self.assertEqual(day_of_week_to_label(date(2026, 8, 1)), "토요일 · 주말")


# ---------------------------------------------------------------------------
# features.py: DB-backed feature gathering
# ---------------------------------------------------------------------------


class FeatureGatheringTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="features@piuda.com", password="sturdy-passw0rd", nickname="피처유저"
        )

    def test_weather_feature_live_reads_cache_and_inverts_cloud_cover(self):
        target_date = date(2026, 7, 28)
        DailyWeather.objects.create(
            date=target_date,
            region="seoul",
            cloud_cover_percent=Decimal("45.00"),
            source="cached",
        )

        with patch("weather.services.get_weather_provider") as mock_get_provider:
            value = features.get_weather_feature_live(target_date)

        # 흐린 정도(45)가 아니라 "쾌청도"(100-45=55)를 반환해야 함
        self.assertEqual(value, Decimal("55.00"))
        mock_get_provider.assert_not_called()

    def test_weather_feature_live_falls_back_to_neutral_on_provider_error(self):
        from weather.services import WeatherProviderError

        target_date = date(2026, 8, 1)

        with patch("weather.services.get_weather_provider") as mock_get_provider:
            mock_get_provider.side_effect = WeatherProviderError("no api key")
            value = features.get_weather_feature_live(target_date)

        self.assertEqual(value, Decimal("50"))

    def test_weather_feature_cached_returns_none_when_missing(self):
        self.assertIsNone(features.get_weather_feature_cached(date(2026, 8, 2)))

    def test_schedule_density_fully_packed_day_gives_zero_free_time(self):
        target_date = date(2026, 7, 15)
        Schedule.objects.create(
            user=self.user,
            title="8시간 근무",
            start_at=timezone.make_aware(timezone.datetime(2026, 7, 15, 9, 0)),
            end_at=timezone.make_aware(timezone.datetime(2026, 7, 15, 17, 0)),
        )

        # 하루 종일 꽉 찬 일정 -> 여유도(free-time goodness)는 0이어야 함
        self.assertEqual(
            features.get_schedule_density_feature(self.user, target_date), Decimal("0")
        )

    def test_schedule_density_clips_hours_outside_the_day(self):
        target_date = date(2026, 7, 16)
        # 23:00 ~ 다음날 03:00 -> 이 날에는 1시간만 걸침 -> 여유도는 (8-1)/8*100 = 87.5
        Schedule.objects.create(
            user=self.user,
            title="야간 일정",
            start_at=timezone.make_aware(timezone.datetime(2026, 7, 16, 23, 0)),
            end_at=timezone.make_aware(timezone.datetime(2026, 7, 17, 3, 0)),
        )

        free_time = features.get_schedule_density_feature(self.user, target_date)
        # day boundary is 23:59:59.999999 (time.max), so the overlap is ~1 hour minus 1 microsecond
        self.assertAlmostEqual(float(free_time), 87.5, places=3)

    def test_sleep_feature_uses_deficit_from_8_hours(self):
        self.user.sleep_hours_baseline = Decimal("4.0")
        self.user.save(update_fields=["sleep_hours_baseline"])
        self.assertEqual(features.get_sleep_feature(self.user), Decimal("50"))

        self.user.sleep_hours_baseline = Decimal("8.0")
        self.user.save(update_fields=["sleep_hours_baseline"])
        self.assertEqual(features.get_sleep_feature(self.user), Decimal("0"))

        self.user.sleep_hours_baseline = None
        self.user.save(update_fields=["sleep_hours_baseline"])
        self.assertEqual(features.get_sleep_feature(self.user), Decimal("0"))

    def test_sleep_feature_clamped_when_baseline_exceeds_8_hours(self):
        self.user.sleep_hours_baseline = Decimal("10.0")
        self.user.save(update_fields=["sleep_hours_baseline"])
        self.assertEqual(features.get_sleep_feature(self.user), Decimal("0"))

    def test_day_of_week_matches_python_weekday(self):
        known_monday = date(2024, 1, 1)  # 2024-01-01 was a Monday
        self.assertEqual(features.get_day_of_week_feature(known_monday), 0)

    def test_training_rows_skip_dates_without_cached_weather(self):
        d1, d2 = date(2026, 6, 1), date(2026, 6, 8)
        CheckIn.objects.create(
            user=self.user,
            date=d1,
            mood_level=3,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=convert_mood_level_to_score(3),
        )
        CheckIn.objects.create(
            user=self.user,
            date=d2,
            mood_level=4,
            energy_level=3,
            sleep_hours=Decimal("7.5"),
            mood_score=convert_mood_level_to_score(4),
        )
        DailyWeather.objects.create(
            date=d1, region="seoul", cloud_cover_percent=Decimal("30.00"), source="cached"
        )
        # d2에는 날씨 캐시를 만들지 않음

        rows = features.get_training_rows(self.user)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], float(convert_mood_level_to_score(3)))

    def test_training_rows_use_each_checkins_actual_sleep_hours_not_baseline(self):
        # baseline은 유저마다 1개뿐이라 모든 row에 재사용하면 분산이 0이 되어 회귀에서 의미 없는 feature가 됨.
        # 학습 데이터는 baseline이 아니라 그 체크인 날의 실제 sleep_hours를 써야 한다.
        self.user.sleep_hours_baseline = Decimal("8.0")
        self.user.save(update_fields=["sleep_hours_baseline"])

        d1, d2 = date(2026, 6, 1), date(2026, 6, 8)
        DailyWeather.objects.create(
            date=d1, region="seoul", cloud_cover_percent=Decimal("50.00"), source="cached"
        )
        DailyWeather.objects.create(
            date=d2, region="seoul", cloud_cover_percent=Decimal("50.00"), source="cached"
        )
        CheckIn.objects.create(
            user=self.user,
            date=d1,
            mood_level=3,
            energy_level=3,
            sleep_hours=Decimal("4.0"),  # baseline(8.0)과 다른 실제 값
            mood_score=convert_mood_level_to_score(3),
        )
        CheckIn.objects.create(
            user=self.user,
            date=d2,
            mood_level=3,
            energy_level=3,
            sleep_hours=Decimal("8.0"),  # baseline과 우연히 같은 값
            mood_score=convert_mood_level_to_score(3),
        )

        rows = features.get_training_rows(self.user)
        # sleep_hours=4.0 -> deficit=4/8*100=50, sleep_hours=8.0 -> deficit=0
        sleep_feature_values = sorted(row[0][2] for row in rows)
        self.assertEqual(sleep_feature_values, [0.0, 50.0])

    def test_training_rows_feed_a_warm_model_that_actually_uses_sleep_variance(self):
        # baseline을 계속 썼다면(과거 버그) sleep 컬럼이 모든 row에서 동일해 분산이 0이 되고,
        # sklearn LinearRegression은 그 컬럼의 계수를 0으로 학습했을 것이다.
        base_date = date(2026, 5, 4)
        sleep_hours_values = [
            Decimal("8.0"),
            Decimal("6.0"),
            Decimal("4.0"),
            Decimal("2.0"),
            Decimal("0.0"),
        ]
        mood_levels = [1, 2, 3, 4, 5]  # sleep feature(0/25/50/75/100)와 mood_score가 정확히 일치

        for i, (sleep_hours, level) in enumerate(zip(sleep_hours_values, mood_levels)):
            d = base_date + timedelta(weeks=i)
            DailyWeather.objects.create(
                date=d, region="seoul", cloud_cover_percent=Decimal("50.00"), source="cached"
            )
            CheckIn.objects.create(
                user=self.user,
                date=d,
                mood_level=level,
                energy_level=3,
                sleep_hours=sleep_hours,
                mood_score=convert_mood_level_to_score(level),
            )

        rows = features.get_training_rows(self.user)
        model = fit_warm_start_model(rows)

        self.assertIsNotNone(model)
        self.assertGreater(abs(model.coef_[2]), 0.5)

    def test_voice_offset_inputs_only_within_window(self):
        target_date = date(2026, 7, 28)
        VoiceEvent.objects.create(
            user=self.user,
            event_date=target_date - timedelta(days=1),
            intensity=Decimal("80.00"),
        )
        VoiceEvent.objects.create(
            user=self.user,
            event_date=target_date - timedelta(days=3),
            intensity=Decimal("80.00"),
        )

        inputs = features.get_voice_offset_inputs(self.user, target_date)
        self.assertEqual(len(inputs), 1)


class WeatherSubscoreTests(TestCase):
    """자가진단 날씨 문항(weight_weather)이 흐림/더위 두 세부 요인 모두에 반영되도록
    weather_feature를 cloud_score/temp_comfort_score로 분리한 계산 검증."""

    def _weather(self, **overrides):
        base = dict(
            date=date(2026, 7, 28),
            region="seoul",
            precipitation_mm=Decimal("0"),
        )
        base.update(overrides)
        return DailyWeather(**base)

    def test_cloud_score_inverts_cloud_cover(self):
        weather = self._weather(cloud_cover_percent=Decimal("30"))
        self.assertEqual(features.get_cloud_score(weather), Decimal("70"))

    def test_cloud_score_neutral_when_missing(self):
        self.assertEqual(features.get_cloud_score(None), Decimal("50"))
        self.assertEqual(
            features.get_cloud_score(self._weather(cloud_cover_percent=None)), Decimal("50")
        )

    def test_temp_comfort_score_full_within_comfort_band(self):
        weather = self._weather(temperature_avg=Decimal("20"))
        self.assertEqual(features.get_temp_comfort_score(weather), Decimal("100"))

    def test_temp_comfort_score_drops_when_too_hot(self):
        # 상한(24)보다 9도 높음 -> 9/15*100=60점 감점 -> 40점
        weather = self._weather(temperature_avg=Decimal("33"))
        self.assertEqual(features.get_temp_comfort_score(weather), Decimal("40"))

    def test_temp_comfort_score_drops_when_too_cold(self):
        # 하한(18)보다 6도 낮음 -> 6/15*100=40점 감점 -> 60점
        weather = self._weather(temperature_avg=Decimal("12"))
        self.assertEqual(features.get_temp_comfort_score(weather), Decimal("60"))

    def test_temp_comfort_score_clamped_at_zero_for_extreme_heat(self):
        weather = self._weather(temperature_avg=Decimal("50"))
        self.assertEqual(features.get_temp_comfort_score(weather), Decimal("0"))

    def test_temp_comfort_score_neutral_when_missing(self):
        self.assertEqual(features.get_temp_comfort_score(None), Decimal("50"))
        self.assertEqual(
            features.get_temp_comfort_score(self._weather(temperature_avg=None)), Decimal("50")
        )

    def test_combine_weighs_worse_subscore_more_than_a_plain_average(self):
        # cloud=100(맑음), temp=0(극단적 폭염) -> 평균이면 50이라 "보통"으로 묻히지만,
        # 더 나쁜 쪽(0)에 0.75 가중치를 줘서 25로 낮게 나와야 한다
        combined = features.combine_weather_subscores(Decimal("100"), Decimal("0"))
        self.assertEqual(combined, Decimal("25"))
        self.assertLess(combined, Decimal("50"))  # 단순 평균보다 낮아야 함

    def test_combine_is_order_independent(self):
        self.assertEqual(
            features.combine_weather_subscores(Decimal("100"), Decimal("0")),
            features.combine_weather_subscores(Decimal("0"), Decimal("100")),
        )

    def test_weather_feature_uses_cloud_only_when_temperature_missing(self):
        # 과거 동작과의 호환성: 기온 정보가 없으면 구름 점수만 사용
        weather = self._weather(cloud_cover_percent=Decimal("45"), temperature_avg=None)
        self.assertEqual(features.get_weather_feature_from_weather(weather), Decimal("55"))

    def test_weather_feature_uses_temp_only_when_cloud_missing(self):
        weather = self._weather(cloud_cover_percent=None, temperature_avg=Decimal("20"))
        self.assertEqual(features.get_weather_feature_from_weather(weather), Decimal("100"))

    def test_weather_feature_neutral_when_weather_is_none(self):
        self.assertEqual(features.get_weather_feature_from_weather(None), Decimal("50"))

    def test_weather_feature_blends_when_both_present(self):
        # cloud_score=100(맑음), temp_comfort_score=40(더움) -> 40*0.75+100*0.25=55
        weather = self._weather(cloud_cover_percent=Decimal("0"), temperature_avg=Decimal("33"))
        self.assertEqual(features.get_weather_feature_from_weather(weather), Decimal("55"))


class WeatherSubfactorClassificationTests(TestCase):
    """generate_comment/generate_action, explanation의 weather 절이 실제로 흐림/더위/추위/비
    중 무엇을 지목해야 하는지 판별하는 classify_weather_subfactor 검증."""

    def _weather(self, **overrides):
        base = dict(
            date=date(2026, 7, 28),
            region="seoul",
            precipitation_mm=Decimal("0"),
            cloud_cover_percent=Decimal("20"),
            temperature_avg=Decimal("20"),
        )
        base.update(overrides)
        return DailyWeather(**base)

    def test_none_weather_returns_none(self):
        self.assertIsNone(features.classify_weather_subfactor(None))

    def test_rain_takes_priority_over_cloud_and_heat(self):
        weather = self._weather(
            precipitation_mm=Decimal("5"), cloud_cover_percent=Decimal("90"), temperature_avg=Decimal("35")
        )
        self.assertEqual(features.classify_weather_subfactor(weather), "rain")

    def test_cloudy_only_bad_case(self):
        # 흐림만 나쁘고 기온은 쾌적
        weather = self._weather(cloud_cover_percent=Decimal("95"), temperature_avg=Decimal("20"))
        self.assertEqual(features.classify_weather_subfactor(weather), "cloudy")

    def test_hot_only_bad_case(self):
        # 기온만 나쁘고(폭염) 구름은 적음
        weather = self._weather(cloud_cover_percent=Decimal("5"), temperature_avg=Decimal("35"))
        self.assertEqual(features.classify_weather_subfactor(weather), "hot")

    def test_cold_only_bad_case(self):
        weather = self._weather(cloud_cover_percent=Decimal("5"), temperature_avg=Decimal("-5"))
        self.assertEqual(features.classify_weather_subfactor(weather), "cold")

    def test_both_bad_case_picks_the_worse_subfactor(self):
        # cloud_score=20(매우 나쁨) < temp_comfort_score=40(나쁨) -> "cloudy"가 원인으로 지목돼야 함
        weather = self._weather(cloud_cover_percent=Decimal("80"), temperature_avg=Decimal("33"))
        self.assertEqual(features.classify_weather_subfactor(weather), "cloudy")


# ---------------------------------------------------------------------------
# services.py: full orchestration, hand-verified end to end
# ---------------------------------------------------------------------------


class PredictionOrchestrationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="predict@piuda.com",
            password="sturdy-passw0rd",
            nickname="예측유저",
            weight_weather=Decimal("60.00"),
            weight_schedule=Decimal("40.00"),
            weight_stranger=Decimal("0.00"),
            sleep_hours_baseline=Decimal("6.0"),
        )

    def test_cold_start_only_matches_hand_calculation(self):
        target_date = date(2026, 7, 15)
        DailyWeather.objects.create(
            date=target_date, region="seoul", cloud_cover_percent=Decimal("80.00"), source="cached"
        )
        Schedule.objects.create(
            user=self.user,
            title="반나절 일정",
            start_at=timezone.make_aware(timezone.datetime(2026, 7, 15, 9, 0)),
            end_at=timezone.make_aware(timezone.datetime(2026, 7, 15, 13, 0)),
        )
        # 구름 80% -> 쾌청도(weather)=20, 4시간 근무(50% 밀도) -> 여유도(schedule)=50
        # cold = (60*20+40*50)/100 = (1200+2000)/100 = 32
        # checkin 0개 -> w=0, warm_score=None, voice_offset=0 -> final=32

        result = calculate_prediction_for_date(self.user, target_date)

        self.assertEqual(result.cold_score, Decimal("32"))
        self.assertIsNone(result.warm_score)
        self.assertEqual(result.blend_weight, Decimal("0"))
        self.assertEqual(result.voice_offset, Decimal("0"))
        self.assertEqual(result.final_score, Decimal("32"))

    def test_voice_offset_is_added_after_blending(self):
        target_date = date(2026, 7, 20)
        DailyWeather.objects.create(
            date=target_date, region="seoul", cloud_cover_percent=Decimal("90.00"), source="cached"
        )
        Schedule.objects.create(
            user=self.user,
            title="하루 종일 근무",
            start_at=timezone.make_aware(timezone.datetime(2026, 7, 20, 9, 0)),
            end_at=timezone.make_aware(timezone.datetime(2026, 7, 20, 17, 0)),
        )
        # 구름 90% -> 쾌청도=10, 하루 종일 근무(꽉 참) -> 여유도=0 -> cold=(60*10+40*0)/100=6
        VoiceEvent.objects.create(
            user=self.user,
            event_date=target_date,
            intensity=Decimal("80.00"),
        )

        result = calculate_prediction_for_date(self.user, target_date)

        self.assertEqual(result.cold_score, Decimal("6"))
        self.assertEqual(result.voice_offset, Decimal("80"))
        self.assertEqual(result.final_score, Decimal("86"))  # 6 + 80, no clamping needed

    def test_final_score_clamped_at_100_even_with_large_voice_offset(self):
        target_date = date(2026, 7, 21)
        DailyWeather.objects.create(
            date=target_date, region="seoul", cloud_cover_percent=Decimal("100.00"), source="cached"
        )
        VoiceEvent.objects.create(
            user=self.user,
            event_date=target_date,
            intensity=Decimal("100.00"),
        )

        result = calculate_prediction_for_date(self.user, target_date)

        self.assertEqual(result.final_score, Decimal("100"))

    def test_warm_start_dominates_once_five_checkins_exist(self):
        base_date = date(2026, 6, 1)
        training_dates = [base_date + timedelta(weeks=i) for i in range(5)]
        weather_values = [Decimal("0"), Decimal("25"), Decimal("50"), Decimal("75"), Decimal("100")]
        mood_levels = [1, 2, 3, 4, 5]  # mood_score exactly matches weather_values via 0/25/50/75/100

        for d, weather_value, level in zip(training_dates, weather_values, mood_levels):
            DailyWeather.objects.create(
                date=d, region="seoul", cloud_cover_percent=weather_value, source="cached"
            )
            CheckIn.objects.create(
                user=self.user,
                date=d,
                mood_level=level,
                energy_level=3,
                sleep_hours=Decimal("7.5"),  # weather 외 다른 feature는 상수로 고정해 weather만의 효과를 검증
                mood_score=convert_mood_level_to_score(level),
            )

        target_date = training_dates[-1] + timedelta(weeks=1)  # 같은 요일 유지
        DailyWeather.objects.create(
            date=target_date, region="seoul", cloud_cover_percent=Decimal("70.00"), source="cached"
        )

        result = calculate_prediction_for_date(self.user, target_date)

        self.assertEqual(result.blend_weight, Decimal("1"))  # 체크인 5개 -> w=1.0
        self.assertIsNotNone(result.warm_score)
        self.assertAlmostEqual(float(result.warm_score), 70.0, delta=1.0)
        self.assertAlmostEqual(float(result.final_score), 70.0, delta=1.0)


class ContributionSignRegressionTests(TestCase):
    """실제 버그 리포트 재현: 날씨가 나쁜데도 contributions.weather가 양수로 나오던 문제.

    원인: weather_feature가 반전되지 않은 raw cloud_cover였고(구름 많음=나쁨인데 값 자체는 큼),
    거기에 더해 기여도 계산이 weight*feature 원시값(항상 비음수)을 그대로 썼기 때문에
    cold_score가 낮아도 weather 기여도는 늘 양수로만 보였다.
    """

    def setUp(self):
        self.user = User.objects.create_user(
            email="signbug@piuda.com",
            password="sturdy-passw0rd",
            nickname="버그재현",
            weight_weather=Decimal("100.00"),
            weight_schedule=Decimal("0.00"),
        )

    @patch("weather.services.get_weather_provider")
    def test_bad_weather_gives_negative_contribution_low_score_and_matching_tip(
        self, mock_get_provider
    ):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("no network in tests")

        target_date = date(2026, 8, 10)
        DailyWeather.objects.create(
            date=target_date,
            region="seoul",
            cloud_cover_percent=Decimal("90.00"),
            precipitation_mm=Decimal("5.00"),
            source="cached",
        )

        result = calculate_prediction_for_date(self.user, target_date)
        weather_contribution = Decimal(result.contributions["weather"])

        # 날씨가 나쁘면(구름 90%) 점수도 낮고, weather 기여도도 음수(깎는 방향)여야 한다
        self.assertLess(result.final_score, Decimal("50"))
        self.assertLess(weather_contribution, Decimal("0"))

        # comment/action/explanation 모두 날씨 얘기를 해야 한다(요구사항 4)
        weather_row = DailyWeather.objects.get(date=target_date, region="seoul")
        comment = generate_comment(result.contributions, weather_row)
        action = generate_action(result.contributions, weather_row)
        self.assertEqual(comment, "비 소식 때문에 기분이 살짝 가라앉을 수 있어요.")
        self.assertEqual(action, "따뜻한 차 한 잔은 어때요")
        self.assertIn("날씨", result.explanation)


class WeatherSubfactorRegressionTests(TestCase):
    """자가진단 날씨 문항(weight_weather) 하나가 흐림/더위 두 세부 요인 모두에 의도적으로
    반영되고, comment/action/explanation이 실제 지배 요인과 방향/내용이 일치하는지
    calculate_prediction_for_date부터 엔드투엔드로 검증(요구사항 4)."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="weathersplit@piuda.com",
            password="sturdy-passw0rd",
            nickname="날씨분리",
            weight_weather=Decimal("100.00"),
            weight_schedule=Decimal("0.00"),
        )

    @patch("weather.services.get_weather_provider")
    def test_cloudy_only_case_blames_cloud_not_heat(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("no network in tests")
        target_date = date(2026, 8, 11)
        DailyWeather.objects.create(
            date=target_date,
            region="seoul",
            cloud_cover_percent=Decimal("95.00"),  # 매우 흐림
            temperature_avg=Decimal("20.00"),  # 쾌적한 기온
            precipitation_mm=Decimal("0.00"),
            source="cached",
        )

        result = calculate_prediction_for_date(self.user, target_date)
        self.assertLess(Decimal(result.contributions["weather"]), Decimal("0"))

        weather_row = DailyWeather.objects.get(date=target_date, region="seoul")
        comment = generate_comment(result.contributions, weather_row)
        action = generate_action(result.contributions, weather_row)

        self.assertIn("흐린", comment)
        self.assertNotIn("더운", comment)
        self.assertIn("기분 전환", action)
        self.assertIn("흐린", result.explanation)
        self.assertNotIn("더운", result.explanation)

    @patch("weather.services.get_weather_provider")
    def test_hot_only_case_blames_heat_not_cloud(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("no network in tests")
        target_date = date(2026, 8, 12)
        DailyWeather.objects.create(
            date=target_date,
            region="seoul",
            cloud_cover_percent=Decimal("5.00"),  # 거의 맑음
            temperature_avg=Decimal("35.00"),  # 폭염
            precipitation_mm=Decimal("0.00"),
            source="cached",
        )

        result = calculate_prediction_for_date(self.user, target_date)
        self.assertLess(Decimal(result.contributions["weather"]), Decimal("0"))

        weather_row = DailyWeather.objects.get(date=target_date, region="seoul")
        comment = generate_comment(result.contributions, weather_row)
        action = generate_action(result.contributions, weather_row)

        self.assertIn("더운", comment)
        self.assertNotIn("흐린", comment)
        self.assertIn("물", action)
        self.assertIn("더운", result.explanation)
        self.assertNotIn("흐린", result.explanation)

    @patch("weather.services.get_weather_provider")
    def test_both_bad_case_blames_the_worse_subfactor(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("no network in tests")
        target_date = date(2026, 8, 13)
        DailyWeather.objects.create(
            date=target_date,
            region="seoul",
            cloud_cover_percent=Decimal("80.00"),  # cloud_score=20 (더 나쁨)
            temperature_avg=Decimal("33.00"),  # temp_comfort_score=40
            precipitation_mm=Decimal("0.00"),
            source="cached",
        )

        result = calculate_prediction_for_date(self.user, target_date)
        self.assertLess(Decimal(result.contributions["weather"]), Decimal("0"))

        weather_row = DailyWeather.objects.get(date=target_date, region="seoul")
        comment = generate_comment(result.contributions, weather_row)

        # cloud_score(20) < temp_comfort_score(40) -> 더 나쁜 쪽인 "흐림"이 원인으로 지목돼야 함
        self.assertIn("흐린", comment)


class GetOrCalculateAndRecalculateTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="cache@piuda.com", password="sturdy-passw0rd", nickname="캐시유저"
        )
        self.target_date = date(2026, 7, 22)

    def test_get_or_calculate_returns_stored_value_without_recomputing(self):
        DailyPrediction.objects.create(
            user=self.user,
            date=self.target_date,
            cold_score=Decimal("11.11"),
            warm_score=None,
            blend_weight=Decimal("0"),
            voice_offset=Decimal("0"),
            final_score=Decimal("11.11"),
            contributions={},
            explanation="저장된 값",
        )

        prediction = get_or_calculate_prediction(self.user, self.target_date)

        self.assertEqual(prediction.final_score, Decimal("11.11"))
        self.assertEqual(prediction.explanation, "저장된 값")

    @patch("weather.services.get_weather_provider")
    def test_get_or_calculate_computes_and_stores_when_missing(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        self.assertEqual(DailyPrediction.objects.count(), 0)

        prediction = get_or_calculate_prediction(self.user, self.target_date)

        self.assertEqual(DailyPrediction.objects.count(), 1)
        self.assertEqual(prediction.date, self.target_date)

    @patch("weather.services.get_weather_provider")
    def test_recalculate_for_dates_upserts_primary_date_without_duplicating_rows(
        self, mock_get_provider
    ):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")

        recalculate_for_dates(self.user, self.target_date)
        first = DailyPrediction.objects.get(user=self.user, date=self.target_date)

        # 날씨 캐시를 직접 채워 재계산 결과가 달라지도록 만든 뒤 다시 재계산
        DailyWeather.objects.create(
            date=self.target_date, region="seoul", cloud_cover_percent=Decimal("99.00"), source="cached"
        )
        recalculate_for_dates(self.user, self.target_date)

        self.assertEqual(
            DailyPrediction.objects.filter(user=self.user, date=self.target_date).count(), 1
        )
        second = DailyPrediction.objects.get(user=self.user, date=self.target_date)
        self.assertNotEqual(first.cold_score, second.cold_score)

    @patch("weather.services.get_weather_provider")
    def test_recalculate_for_dates_skips_secondary_date_without_saved_prediction(
        self, mock_get_provider
    ):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        secondary_date = self.target_date + timedelta(days=1)
        self.assertFalse(
            DailyPrediction.objects.filter(user=self.user, date=secondary_date).exists()
        )

        results = recalculate_for_dates(
            self.user, self.target_date, secondary_dates=[secondary_date]
        )

        # secondary_date(D+1)는 저장된 예측이 없었으므로 새로 생성되지 않고 건너뛰어야 한다
        self.assertFalse(
            DailyPrediction.objects.filter(user=self.user, date=secondary_date).exists()
        )
        self.assertEqual(len(results), 1)  # primary_date만 반환
        self.assertTrue(DailyPrediction.objects.filter(user=self.user, date=self.target_date).exists())

    @patch("weather.services.get_weather_provider")
    def test_recalculate_for_dates_updates_secondary_date_with_saved_prediction(
        self, mock_get_provider
    ):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        secondary_date = self.target_date + timedelta(days=1)
        DailyPrediction.objects.create(
            user=self.user,
            date=secondary_date,
            cold_score=Decimal("11.11"),
            blend_weight=Decimal("0"),
            final_score=Decimal("11.11"),
        )

        recalculate_for_dates(self.user, self.target_date, secondary_dates=[secondary_date])

        self.assertEqual(
            DailyPrediction.objects.filter(user=self.user, date=secondary_date).count(), 1
        )
        updated = DailyPrediction.objects.get(user=self.user, date=secondary_date)
        self.assertNotEqual(updated.final_score, Decimal("11.11"))


# ---------------------------------------------------------------------------
# views.py: endpoint-level tests
# ---------------------------------------------------------------------------


class PredictionViewTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="view@piuda.com", password="sturdy-passw0rd", nickname="뷰유저"
        )
        self.client.credentials(**auth_headers_for(self.user))

    def test_monthly_requires_authentication(self):
        self.client.credentials()
        response = self.client.get(reverse("prediction-monthly"), {"year": 2026, "month": 7})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_monthly_requires_year_and_month(self):
        response = self.client.get(reverse("prediction-monthly"))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_monthly_does_not_auto_generate_predictions(self):
        # 요구사항: monthly 뷰는 절대 즉석 계산/저장을 하지 않는다
        response = self.client.get(reverse("prediction-monthly"), {"year": 2026, "month": 7})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])
        self.assertEqual(DailyPrediction.objects.count(), 0)

    def test_monthly_only_returns_dates_with_saved_predictions(self):
        DailyPrediction.objects.create(
            user=self.user,
            date=date(2026, 7, 5),
            cold_score=Decimal("70"),
            blend_weight=Decimal("0"),
            final_score=Decimal("70"),
        )
        DailyPrediction.objects.create(
            user=self.user,
            date=date(2026, 7, 20),
            cold_score=Decimal("40"),
            blend_weight=Decimal("0"),
            final_score=Decimal("40"),
        )
        # 이 달의 다른 날짜(예: 7/1, 7/31)는 예측이 없으므로 응답에 없어야 함

        response = self.client.get(reverse("prediction-monthly"), {"year": 2026, "month": 7})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(
            [entry["date"] for entry in response.data], ["2026-07-05", "2026-07-20"]
        )

    def test_monthly_excludes_other_users_predictions(self):
        other_user = User.objects.create_user(
            email="other-view@piuda.com", password="sturdy-passw0rd", nickname="다른유저"
        )
        DailyPrediction.objects.create(
            user=other_user,
            date=date(2026, 7, 10),
            cold_score=Decimal("50"),
            blend_weight=Decimal("0"),
            final_score=Decimal("50"),
        )

        response = self.client.get(reverse("prediction-monthly"), {"year": 2026, "month": 7})

        self.assertEqual(response.data, [])

    def test_monthly_excludes_dates_outside_requested_month(self):
        DailyPrediction.objects.create(
            user=self.user,
            date=date(2026, 6, 30),
            cold_score=Decimal("50"),
            blend_weight=Decimal("0"),
            final_score=Decimal("50"),
        )
        DailyPrediction.objects.create(
            user=self.user,
            date=date(2026, 8, 1),
            cold_score=Decimal("50"),
            blend_weight=Decimal("0"),
            final_score=Decimal("50"),
        )

        response = self.client.get(reverse("prediction-monthly"), {"year": 2026, "month": 7})

        self.assertEqual(response.data, [])

    def test_monthly_uses_checkin_mood_level_over_prediction_when_both_exist(self):
        target_date = date(2026, 7, 12)
        DailyPrediction.objects.create(
            user=self.user,
            date=target_date,
            cold_score=Decimal("70"),
            blend_weight=Decimal("0"),
            final_score=Decimal("70"),  # 예측만 봤다면 "매우 좋음"
        )
        CheckIn.objects.create(
            user=self.user,
            date=target_date,
            mood_level=1,  # 실제 체크인은 "매우 안좋음"
            energy_level=3,
            sleep_hours=Decimal("7.0"),
            mood_score=convert_mood_level_to_score(1),
        )

        response = self.client.get(reverse("prediction-monthly"), {"year": 2026, "month": 7})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        entry = response.data[0]
        self.assertEqual(entry["date"], "2026-07-12")
        self.assertEqual(entry["mood_level"], "매우 안좋음")
        self.assertEqual(entry["source"], "checkin")

    def test_monthly_falls_back_to_prediction_mood_level_without_checkin(self):
        DailyPrediction.objects.create(
            user=self.user,
            date=date(2026, 7, 12),
            cold_score=Decimal("70"),
            blend_weight=Decimal("0"),
            final_score=Decimal("70"),
        )

        response = self.client.get(reverse("prediction-monthly"), {"year": 2026, "month": 7})

        entry = response.data[0]
        self.assertEqual(entry["mood_level"], "좋음")  # score_to_mood_level(70) == "좋음" (<80)
        self.assertEqual(entry["source"], "prediction")

    def test_monthly_includes_checkin_only_date_with_no_saved_prediction(self):
        CheckIn.objects.create(
            user=self.user,
            date=date(2026, 7, 3),
            mood_level=4,
            energy_level=3,
            sleep_hours=Decimal("7.0"),
            mood_score=convert_mood_level_to_score(4),
        )

        response = self.client.get(reverse("prediction-monthly"), {"year": 2026, "month": 7})

        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["date"], "2026-07-03")
        self.assertEqual(response.data[0]["mood_level"], "좋음")
        self.assertEqual(response.data[0]["source"], "checkin")

    def test_daily_trigger_then_monthly_shows_the_generated_date(self):
        # daily "예측하기" 흐름으로 생성한 날짜가 monthly 응답에 나타나야 한다
        with patch("weather.services.get_weather_provider") as mock_get_provider:
            from weather.services import WeatherProviderError

            mock_get_provider.side_effect = WeatherProviderError(
                "테스트에서는 외부 API를 호출하지 않음"
            )
            daily_response = self.client.get(
                reverse("prediction-daily"), {"date": "2026-07-15"}
            )
        self.assertEqual(daily_response.status_code, status.HTTP_200_OK)
        self.assertTrue(DailyPrediction.objects.filter(user=self.user, date=date(2026, 7, 15)).exists())

        monthly_response = self.client.get(
            reverse("prediction-monthly"), {"year": 2026, "month": 7}
        )

        self.assertEqual(len(monthly_response.data), 1)
        self.assertEqual(monthly_response.data[0]["date"], "2026-07-15")

    def test_daily_requires_authentication(self):
        self.client.credentials()
        response = self.client.get(reverse("prediction-daily"), {"date": "2026-07-28"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_daily_requires_date_param(self):
        response = self.client.get(reverse("prediction-daily"))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("weather.services.get_weather_provider")
    def test_daily_response_has_frontend_fields_and_nested_debug(self, mock_get_provider):
        # 테스트 가능한 전체 경로: GET /api/predictions/daily/?date=2026-07-28
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")

        response = self.client.get(reverse("prediction-daily"), {"date": "2026-07-28"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        for field in ("date", "mood_level", "comment", "action", "reasons", "calculated_at", "debug"):
            self.assertIn(field, response.data)

        self.assertIn(
            response.data["mood_level"],
            {"매우 안좋음", "안좋음", "보통", "좋음", "매우 좋음"},
        )
        self.assertNotIn("tip", response.data)
        self.assertNotIn("explanation", response.data)
        self.assertNotIn("contribution_explanations", response.data)
        self.assertNotIn("cold_score", response.data)  # 최상위가 아니라 debug 안에 있어야 함

        for field in (
            "cold_score",
            "warm_score",
            "blend_weight",
            "voice_offset",
            "final_score",
            "contributions",
        ):
            self.assertIn(field, response.data["debug"])

        for factor in ("weather", "sleep", "schedule", "day_of_week"):
            self.assertIn(factor, response.data["reasons"])
            self.assertIn("label", response.data["reasons"][factor])
            self.assertIn("impact", response.data["reasons"][factor])
            self.assertIn(
                response.data["reasons"][factor]["impact"],
                {"영향 큼", "보통", "영향 적음"},
            )

    @patch("weather.services.get_weather_provider")
    def test_daily_reasons_reflect_weather_and_schedule_state(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        DailyWeather.objects.create(
            date=date(2026, 7, 29),
            region="seoul",
            cloud_cover_percent=Decimal("90.00"),
            precipitation_mm=Decimal("0.00"),
            temperature_avg=Decimal("22.00"),
            source="cached",
        )

        response = self.client.get(reverse("prediction-daily"), {"date": "2026-07-29"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["reasons"]["weather"]["label"], "흐림")
        # 일정이 하나도 없으므로 완전히 여유로운 하루 -> "여유"
        self.assertEqual(response.data["reasons"]["schedule"]["label"], "여유")
        self.assertEqual(response.data["reasons"]["day_of_week"]["label"], "수요일 · 평일")

    @patch("weather.services.get_weather_provider")
    def test_daily_actual_reflects_checkin_mood_level_when_present(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        target_date = date(2026, 7, 30)
        CheckIn.objects.create(
            user=self.user,
            date=target_date,
            mood_level=2,
            energy_level=3,
            sleep_hours=Decimal("6.0"),
            mood_score=convert_mood_level_to_score(2),
        )

        response = self.client.get(reverse("prediction-daily"), {"date": "2026-07-30"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["actual"]["mood_level"], "안좋음")
        # 예측 카드용 mood_level은 체크인과 무관하게 예측값을 그대로 유지해야 한다(예측 vs 실제 비교)
        self.assertIn(response.data["mood_level"], {"매우 안좋음", "안좋음", "보통", "좋음", "매우 좋음"})

    @patch("weather.services.get_weather_provider")
    def test_daily_actual_mood_level_is_null_without_checkin(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")

        response = self.client.get(reverse("prediction-daily"), {"date": "2026-07-31"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["actual"]["mood_level"])

    @patch("weather.services.get_weather_provider")
    def test_daily_sleep_label_uses_checkin_sleep_hours_over_baseline(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        self.user.sleep_hours_baseline = Decimal("8.0")
        self.user.save(update_fields=["sleep_hours_baseline"])
        target_date = date(2026, 8, 1)
        CheckIn.objects.create(
            user=self.user,
            date=target_date,
            mood_level=3,
            energy_level=3,
            sleep_hours=Decimal("4.5"),  # baseline(8.0)과 다른 그날의 실측값
            mood_score=convert_mood_level_to_score(3),
        )

        response = self.client.get(reverse("prediction-daily"), {"date": "2026-08-01"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["reasons"]["sleep"]["label"], "4.5시간")

    @patch("weather.services.get_weather_provider")
    def test_daily_sleep_label_falls_back_to_baseline_without_checkin(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        self.user.sleep_hours_baseline = Decimal("7.0")
        self.user.save(update_fields=["sleep_hours_baseline"])

        response = self.client.get(reverse("prediction-daily"), {"date": "2026-08-02"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["reasons"]["sleep"]["label"], "7.0시간")

    @patch("weather.services.get_weather_provider")
    def test_daily_sleep_label_falls_back_to_baseline_when_checkin_missing_sleep_hours(
        self, mock_get_provider
    ):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        self.user.sleep_hours_baseline = Decimal("6.5")
        self.user.save(update_fields=["sleep_hours_baseline"])
        target_date = date(2026, 8, 3)
        # CheckIn.sleep_hours는 DB에 NOT NULL이라 실제 저장으로는 재현할 수 없으므로,
        # 방어 코드 검증을 위해 뷰가 쓰는 filter(date=target_date) 호출만 sleep_hours=None인
        # (미저장) 인스턴스를 반환하도록 모킹한다. 다른 CheckIn 조회(예: services.py의
        # checkin_count 집계)는 실제 매니저로 그대로 통과시켜야 예측 계산이 깨지지 않는다.
        unsaved_checkin = CheckIn(
            user=self.user,
            date=target_date,
            mood_level=3,
            energy_level=3,
            sleep_hours=None,
            mood_score=convert_mood_level_to_score(3),
        )
        real_filter = CheckIn.objects.filter

        def filter_side_effect(*args, **kwargs):
            if kwargs.get("date") == target_date:
                mock_queryset = MagicMock()
                mock_queryset.first.return_value = unsaved_checkin
                return mock_queryset
            return real_filter(*args, **kwargs)

        with patch("predictions.views.CheckIn.objects.filter", side_effect=filter_side_effect):
            response = self.client.get(reverse("prediction-daily"), {"date": "2026-08-03"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["reasons"]["sleep"]["label"], "6.5시간")

    @patch("weather.services.get_weather_provider")
    def test_daily_sleep_label_shows_no_info_without_checkin_or_baseline(self, mock_get_provider):
        from weather.services import WeatherProviderError

        mock_get_provider.side_effect = WeatherProviderError("테스트에서는 외부 API를 호출하지 않음")
        self.user.sleep_hours_baseline = None
        self.user.save(update_fields=["sleep_hours_baseline"])

        response = self.client.get(reverse("prediction-daily"), {"date": "2026-08-04"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["reasons"]["sleep"]["label"], "정보 없음")
