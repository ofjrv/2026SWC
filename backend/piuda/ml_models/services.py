from django.contrib.auth import get_user_model
from django.utils import timezone

from checkins.models import CheckIn
from predictions.models import DailyPrediction
from predictions.scoring import compute_blend_weight

from .models import ModelState

User = get_user_model()


def users_with_checkins_today():
    """오늘 새로 생긴 체크인이 1개라도 있는 유저 목록 (오차 임계값이 아니라 존재 여부만으로 판단)."""
    today = timezone.localdate()
    user_ids = CheckIn.objects.filter(date=today).values_list("user_id", flat=True).distinct()
    return User.objects.filter(id__in=user_ids)


def retrain_user_model(user) -> ModelState:
    """한 유저의 모델 상태를 갱신한다.

    management command(야간 배치)와 POST /api/ml-models/retrain/ 가 반드시 이 함수를 공통으로 호출해야
    로직이 두 곳으로 갈라지지 않는다.
    """
    checkin_count = CheckIn.objects.filter(user=user).count()
    blend_weight = compute_blend_weight(checkin_count)

    state, _created = ModelState.objects.update_or_create(
        user=user,
        defaults={
            "last_trained_at": timezone.now(),
            "checkins_used_count": checkin_count,
            "blend_weight": blend_weight,
        },
    )

    # 재학습된 모델이 "다음 예측부터" 반영되도록, 이미 캐시된 미래 예측은 지워서 다음 조회 시 새로 계산되게 한다.
    # (그날/과거 예측은 재계산하지 않는다는 원칙에 따라 오늘 이전은 건드리지 않음)
    DailyPrediction.objects.filter(user=user, date__gt=timezone.localdate()).delete()

    return state


def run_nightly_retrain() -> list[ModelState]:
    """오늘 체크인이 생긴 유저만 골라 retrain_user_model을 호출. management command에서 사용."""
    return [retrain_user_model(user) for user in users_with_checkins_today()]
