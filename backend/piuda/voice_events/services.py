from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from predictions.services import recalculate_for_dates

from .analysis import get_analyzer
from .models import VoiceEvent


def create_voice_event(user, audio_file) -> VoiceEvent:
    analyzer = get_analyzer()
    result = analyzer.analyze(audio_file)

    event_date = timezone.localdate()
    audio_file.seek(0)
    event = VoiceEvent.objects.create(
        user=user,
        audio_file=audio_file,
        event_date=event_date,
        transcript=result.transcript,
        pitch_mean=result.features.pitch_mean,
        speech_rate=result.features.speech_rate,
        energy_mean=result.features.energy_mean,
        intensity=Decimal(str(result.intensity)),
    )

    recalculate_for_dates(user=user, dates=[event_date, event_date + timedelta(days=1)])

    return event
