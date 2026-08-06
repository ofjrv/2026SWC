from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from predictions.services import recalculate_for_dates

from .analysis import get_analyzer
from .models import VoiceEvent


def create_voice_event(user, audio_file) -> VoiceEvent:
    # 원본 오디오 파일은 분석(STT+피처 추출)에만 쓰고 저장하지 않는다. analyze()가 참조를 들고 있는 동안만
    # 유효하면 되고, 리턴 후에는 Django가 요청 처리 종료 시 업로드 임시 파일을 정리한다.
    analyzer = get_analyzer()
    result = analyzer.analyze(audio_file)

    event_date = timezone.localdate()
    event = VoiceEvent.objects.create(
        user=user,
        event_date=event_date,
        transcript=result.transcript,
        pitch_mean=result.features.pitch_mean,
        speech_rate=result.features.speech_rate,
        energy_mean=result.features.energy_mean,
        intensity=Decimal(str(result.intensity)),
    )

    recalculate_for_dates(
        user=user, primary_date=event_date, secondary_dates=[event_date + timedelta(days=1)]
    )

    return event
