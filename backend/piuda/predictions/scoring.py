from datetime import date as date_type
from decimal import Decimal

NEUTRAL_SCORE = Decimal("50")  # 0~100 스케일 feature의 중립 기준점(contributions 부호 계산 기준)
NEUTRAL_DAY_OF_WEEK = Decimal("3")  # 요일(0~6)의 중립 기준점. 요일 자체엔 좋고 나쁨이 없어 임의의 중간값 사용


def clamp_0_100(value: Decimal) -> Decimal:
    return max(Decimal("0"), min(Decimal("100"), value))


def _cold_weight_shares(weight_weather: Decimal, weight_schedule: Decimal) -> dict:
    total_weight = weight_weather + weight_schedule
    if total_weight == 0:
        # 자가진단 가중치가 전혀 없으면(둘 다 0) 두 feature를 동일 비중으로 취급
        return {"weather": Decimal("0.5"), "schedule": Decimal("0.5")}
    return {
        "weather": weight_weather / total_weight,
        "schedule": weight_schedule / total_weight,
    }


def compute_cold_score(
    weight_weather: Decimal,
    weight_schedule: Decimal,
    weather_feature: Decimal,
    schedule_feature: Decimal,
) -> Decimal:
    # 콜드스타트: 자가진단 가중치 × 당일 feature 가중합 -> 0~100 정규화(가중 평균)
    # weather_feature/schedule_feature는 features.py에서 이미 "높을수록 좋음"으로 반전되어 들어온다.
    shares = _cold_weight_shares(weight_weather, weight_schedule)
    return clamp_0_100(shares["weather"] * weather_feature + shares["schedule"] * schedule_feature)


def cold_contribution_terms(
    weight_weather: Decimal,
    weight_schedule: Decimal,
    weather_feature: Decimal,
    schedule_feature: Decimal,
) -> dict:
    """cold_score가 중립값(50)에서 얼마나, 어느 요인 때문에 벗어났는지의 신호 있는 분해.

    weight*feature를 그대로 쓰면(과거 버그) feature가 항상 0~100(비음수)이라 요인이 늘 "양의 기여"로만
    보이는 문제가 있었다. 대신 feature의 중립값(50) 대비 편차에 비중을 곱해서, 점수를 올렸으면 +, 내렸으면
    -가 나오도록 한다. 두 항의 합은 정확히 (cold_score - 50)과 같다.
    """
    shares = _cold_weight_shares(weight_weather, weight_schedule)
    return {
        "weather": shares["weather"] * (weather_feature - NEUTRAL_SCORE),
        "schedule": shares["schedule"] * (schedule_feature - NEUTRAL_SCORE),
    }


def fit_warm_start_model(training_rows: list[tuple[tuple[float, float, float, int], float]]):
    if not training_rows:
        return None

    from sklearn.linear_model import LinearRegression

    X = [list(features) for features, _target in training_rows]
    y = [target for _features, target in training_rows]

    model = LinearRegression()
    model.fit(X, y)
    return model


def predict_warm_score(model, features: tuple[float, float, float, int]) -> Decimal | None:
    if model is None:
        return None
    predicted = model.predict([list(features)])[0]
    return clamp_0_100(Decimal(str(round(float(predicted), 2))))


def warm_weighted_terms(model, features: tuple[float, float, float, int]) -> dict:
    """학습된 계수 기준으로, 각 feature가 중립값에서 벗어난 정도가 예측치를 얼마나 밀어올리는지/내리는지 분해.

    coef*feature를 그대로 쓰면(과거 버그) feature 값 자체의 크기와 "점수를 올렸는지/내렸는지"가 뒤섞인다.
    대신 coef*(feature-중립값)을 사용해서, 중립보다 좋은 값이면 +, 나쁜 값이면 -가 나오도록 한다.
    weather/schedule/sleep은 0~100 스케일이라 중립값 50, day_of_week은 0~6 스케일이라 중립값 3을 쓴다.
    """
    if model is None:
        return {
            "weather": Decimal("0"),
            "schedule": Decimal("0"),
            "sleep": Decimal("0"),
            "day_of_week": Decimal("0"),
        }

    coef = model.coef_
    neutral = (NEUTRAL_SCORE, NEUTRAL_SCORE, NEUTRAL_SCORE, NEUTRAL_DAY_OF_WEEK)
    deviations = [Decimal(str(features[i])) - neutral[i] for i in range(4)]
    return {
        "weather": Decimal(str(round(float(coef[0]) * float(deviations[0]), 4))),
        "schedule": Decimal(str(round(float(coef[1]) * float(deviations[1]), 4))),
        "sleep": Decimal(str(round(float(coef[2]) * float(deviations[2]), 4))),
        "day_of_week": Decimal(str(round(float(coef[3]) * float(deviations[3]), 4))),
    }


def compute_blend_weight(checkin_count: int) -> Decimal:
    # w = min(체크인_개수 / 5, 1.0)
    return min(Decimal(checkin_count) / Decimal("5"), Decimal("1"))


def blend_scores(
    cold_score: Decimal, warm_score: Decimal | None, checkin_count: int
) -> tuple[Decimal, Decimal]:
    # final_score = cold_score * (1 - w) + warm_score * w
    w = compute_blend_weight(checkin_count)
    effective_warm = warm_score if warm_score is not None else Decimal("0")
    blended = cold_score * (Decimal("1") - w) + effective_warm * w
    return blended, w


def calculate_total_voice_offset(
    events: list[tuple[float, date_type]], target_date: date_type, max_days: float = 2
) -> Decimal:
    """events: (intensity, event_date) 튜플 목록. impact(t) = intensity * max(0, 1 - t/max_days) 합산."""
    from voice_events.analysis import calculate_impact

    total = Decimal("0")
    for intensity, event_date in events:
        days_elapsed = (target_date - event_date).days
        impact = calculate_impact(intensity, days_elapsed, max_days=max_days)
        total += Decimal(str(round(impact, 2)))
    return total


def decompose_contributions(
    cold_terms: dict, warm_terms: dict, w: Decimal, voice_offset: Decimal
) -> dict:
    """요인별 기여도(%) 분해. 부호 있는 %로, 절대값 합이 100이 되도록 정규화."""
    raw = {
        "weather": cold_terms["weather"] * (Decimal("1") - w) + warm_terms["weather"] * w,
        "schedule": cold_terms["schedule"] * (Decimal("1") - w) + warm_terms["schedule"] * w,
        "sleep": warm_terms["sleep"] * w,
        "day_of_week": warm_terms["day_of_week"] * w,
        "voice_event": voice_offset,
    }

    total_abs = sum(abs(value) for value in raw.values())
    if total_abs == 0:
        return {key: Decimal("0.00") for key in raw}

    return {
        key: (value / total_abs * Decimal("100")).quantize(Decimal("0.01"))
        for key, value in raw.items()
    }
