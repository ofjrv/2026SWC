import os
import tempfile
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings


@dataclass
class VoiceFeatures:
    pitch_mean: float
    speech_rate: float
    energy_mean: float


@dataclass
class EmotionAnalysisResult:
    transcript: str
    features: VoiceFeatures
    intensity: float  # 0~100


class EmotionAnalyzer(ABC):
    """STT + 음성 피처 추출 + 감정 강도 산출을 하나로 묶은 인터페이스.

    모델을 교체하려면 이 클래스를 구현하는 새 analyzer만 만들고
    get_analyzer()가 반환하는 인스턴스만 바꾸면 된다.
    """

    @abstractmethod
    def analyze(self, audio_file) -> EmotionAnalysisResult:
        raise NotImplementedError


class WhisperLibrosaAnalyzer(EmotionAnalyzer):
    def __init__(self, whisper_model):
        self._whisper_model = whisper_model

    def analyze(self, audio_file) -> EmotionAnalysisResult:
        with _ensure_local_path(audio_file) as audio_path:
            transcript = self._transcribe(audio_path)
            features = self._extract_features(audio_path)

        intensity = self._compute_intensity(features)
        return EmotionAnalysisResult(transcript=transcript, features=features, intensity=intensity)

    def _transcribe(self, audio_path: str) -> str:
        segments, _info = self._whisper_model.transcribe(audio_path)
        return "".join(segment.text for segment in segments).strip()

    def _extract_features(self, audio_path: str) -> VoiceFeatures:
        import librosa
        import numpy as np

        y, sr = librosa.load(audio_path, sr=None)

        pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
        voiced_pitches = pitches[magnitudes > np.median(magnitudes)]
        pitch_mean = float(np.mean(voiced_pitches)) if voiced_pitches.size else 0.0

        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        speech_rate = float(tempo)

        energy_mean = float(np.mean(librosa.feature.rms(y=y)))

        return VoiceFeatures(pitch_mean=pitch_mean, speech_rate=speech_rate, energy_mean=energy_mean)

    def _compute_intensity(self, features: VoiceFeatures) -> float:
        # 피치/에너지가 높을수록 감정 강도가 크다는 단순 가중합 가정. 모델 교체 시 이 메서드만 바꾸면 됨.
        normalized_pitch = min(features.pitch_mean / 300.0, 1.0)
        normalized_energy = min(features.energy_mean / 0.1, 1.0)
        intensity = (normalized_pitch * 0.5 + normalized_energy * 0.5) * 100
        return round(intensity, 2)


@contextmanager
def _ensure_local_path(audio_file):
    """Django 업로드 파일 객체를 librosa/whisper가 읽을 수 있는 로컬 경로로 변환."""
    temporary_file_path = getattr(audio_file, "temporary_file_path", None)
    if temporary_file_path:
        yield temporary_file_path()
        return

    suffix = Path(getattr(audio_file, "name", "") or "audio").suffix or ".wav"
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    try:
        for chunk in audio_file.chunks():
            tmp.write(chunk)
        tmp.close()
        yield tmp.name
    finally:
        os.unlink(tmp.name)


_whisper_model = None


def get_whisper_model():
    """faster-whisper 모델은 프로세스당 한 번만 로드해서 재사용 (요청마다 로드 금지)."""
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel

        _whisper_model = WhisperModel(
            settings.WHISPER_MODEL_SIZE,
            device=settings.WHISPER_DEVICE,
            compute_type=settings.WHISPER_COMPUTE_TYPE,
        )
    return _whisper_model


def get_analyzer() -> EmotionAnalyzer:
    return WhisperLibrosaAnalyzer(get_whisper_model())


def calculate_impact(intensity: float, days_elapsed: float, max_days: float = 2) -> float:
    # 선형 감쇠: impact(t) = intensity * max(0, 1 - t/max_days). t>=max_days면 영향 0.
    return float(intensity) * max(0.0, 1 - days_elapsed / max_days)
