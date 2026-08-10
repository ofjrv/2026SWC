# 피우다 백엔드

## 환경 설정

```
# Windows
..\venv\Scripts\activate

pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## ffmpeg (필수, voice_events 오디오 분석용)

프론트에서 녹음한 오디오는 webm 등 압축 포맷으로 업로드됩니다. `voice_events` 앱은 업로드된
오디오를 pydub으로 16kHz mono wav로 변환한 뒤 librosa/faster-whisper에 넘기는데, 이 변환은
시스템에 설치된 **ffmpeg 실행 파일**에 의존합니다 (pydub 자체는 pip 패키지지만 내부적으로
ffmpeg 바이너리를 서브프로세스로 호출합니다). ffmpeg이 없으면 `/api/voice-events/` 업로드가
400 오류(`"오디오 파일을 처리할 수 없습니다. 지원 포맷을 확인해주세요"`)로 실패합니다.

설치 후 `ffmpeg -version`으로 PATH에 잡히는지 확인하세요.

- Windows: https://ffmpeg.org/download.html 에서 빌드를 받아 압축 해제 후 `bin/` 폴더를 PATH에 추가 (또는 `winget install ffmpeg` / `choco install ffmpeg`)
- macOS: `brew install ffmpeg`
- Linux: `apt install ffmpeg` (배포판에 따라 상이)
