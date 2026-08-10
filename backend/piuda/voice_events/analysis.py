import os
import tempfile
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings


class AudioProcessingError(Exception):
    """업로드된 오디오를 디코딩/변환할 수 없을 때(예: webm인데 ffmpeg 미설치, 파일 손상).
    500이 아니라 400으로 응답해야 하므로 뷰가 이 예외를 별도로 잡아 처리한다."""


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

        with _convert_to_wav(audio_path) as wav_path:
            y, sr = librosa.load(wav_path, sr=None)

        pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
        voiced_pitches = pitches[magnitudes > np.median(magnitudes)]
        pitch_mean = float(np.mean(voiced_pitches)) if voiced_pitches.size else 0.0

        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        # librosa 0.10+에서 beat_track의 tempo는 스칼라가 아니라 (1,) 배열을 반환하므로
        # float(tempo)가 TypeError를 던진다. .item()은 스칼라/배열 둘 다 안전하게 처리한다.
        speech_rate = float(np.asarray(tempo).item())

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
        _unlink_best_effort(tmp.name)


@contextmanager
def _convert_to_wav(audio_path: str):
    """librosa/soundfile가 직접 열지 못하는 포맷(webm 등)을 pydub(ffmpeg)로 16kHz mono wav로
    변환한 임시 파일 경로를 내어준다. pydub/ffmpeg 부재나 디코딩 실패는 AudioProcessingError로
    통일해서 뷰가 500 대신 400을 반환하게 한다. 변환용 임시 파일은 사용 후 반드시 삭제한다."""
    from pydub import AudioSegment
    from pydub.exceptions import CouldntDecodeError

    try:
        audio_segment = AudioSegment.from_file(audio_path)
    except (CouldntDecodeError, OSError) as exc:
        raise AudioProcessingError(
            "오디오 파일을 처리할 수 없습니다. 지원 포맷을 확인해주세요."
        ) from exc

    audio_segment = audio_segment.set_frame_rate(16000).set_channels(1)

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    try:
        audio_segment.export(tmp.name, format="wav")
        yield tmp.name
    finally:
        _unlink_best_effort(tmp.name)


def _unlink_best_effort(path: str) -> None:
    """임시 파일 삭제는 best-effort로 처리한다. pydub은 ffprobe/ffmpeg 탐색에 실패하면(바이너리 미설치)
    원본 파일에 대해 자신이 연 파일 핸들을 닫지 않고 예외를 던지는 버그가 있는데(mediainfo_json이
    Popen 실패로 file.close() 이전에 예외를 냄), Windows에서는 그 핸들이 열려 있는 동안 같은 경로를
    unlink하면 PermissionError가 나서 원래 던지려던 AudioProcessingError(400)를 덮어써버린다.
    임시 파일 삭제 실패는 OS 임시 디렉터리 정리에 맡기고, 실제 분석 에러를 그대로 전달한다."""
    try:
        os.unlink(path)
    except OSError:
        pass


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
