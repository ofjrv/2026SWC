from django.dispatch import receiver

from checkins.signals import checkin_created


@receiver(checkin_created)
def handle_new_checkin(sender, checkin, **kwargs):
    # 재학습 트리거 연결점: 실제 재학습 로직(management command 호출 등)은 이후 여기서 구현
    pass
