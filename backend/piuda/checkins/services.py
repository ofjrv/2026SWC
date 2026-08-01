from decimal import Decimal

from .models import CheckIn
from .signals import checkin_created


class CheckinAlreadyExistsError(Exception):
    pass


def convert_mood_level_to_score(mood_level: int) -> Decimal:
    # min-max normalization (min=1, max=5): score = (level-1)/(5-1)*100 -> 1→0, 2→25, 3→50, 4→75, 5→100 균등 매핑
    return Decimal(mood_level - 1) / Decimal(4) * Decimal(100)


def create_checkin(
    user, date, mood_level: int, energy_level: int, sleep_hours: Decimal
) -> CheckIn:
    if CheckIn.objects.filter(user=user, date=date).exists():
        raise CheckinAlreadyExistsError(
            "이미 등록된 체크인입니다. 수정은 PATCH를 이용해주세요."
        )

    checkin = CheckIn.objects.create(
        user=user,
        date=date,
        mood_level=mood_level,
        energy_level=energy_level,
        sleep_hours=sleep_hours,
        mood_score=convert_mood_level_to_score(mood_level),
    )
    checkin_created.send(sender=CheckIn, checkin=checkin)
    return checkin


def update_checkin(
    checkin: CheckIn, mood_level: int, energy_level: int, sleep_hours: Decimal
) -> CheckIn:
    checkin.mood_level = mood_level
    checkin.energy_level = energy_level
    checkin.sleep_hours = sleep_hours
    checkin.mood_score = convert_mood_level_to_score(mood_level)
    checkin.save(
        update_fields=["mood_level", "energy_level", "sleep_hours", "mood_score", "updated_at"]
    )
    return checkin