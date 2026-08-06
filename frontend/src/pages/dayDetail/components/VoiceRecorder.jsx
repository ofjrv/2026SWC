import React, { useEffect, useRef, useState } from "react";
import { uploadVoiceEvent } from "../../../api/voiceEvents";
import "./voiceRecorder.scss";

const MAX_SECONDS = 60; // 최대 1분

// 단계: "idle"(시작 전) -> "permission"(권한 요청 중) -> "recording"(녹음 중) -> "uploading"(업로드 중)
const VoiceRecorder = ({ onClose, onUploaded }) => {
  const [stage, setStage] = useState("idle");
  const [seconds, setSeconds] = useState(0);
  const [errorMessage, setErrorMessage] = useState("");

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const timerRef = useRef(null);

  useEffect(() => {
    return () => {
      stopStream();
      clearInterval(timerRef.current);
    };
  }, []);

  const stopStream = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  };

  const handleStart = async () => {
    setStage("permission");
    setErrorMessage("");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const recorder = new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;
      chunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = () => {
        stopStream();
      };

      recorder.start();
      setStage("recording");
      setSeconds(0);

      timerRef.current = setInterval(() => {
        setSeconds((prev) => {
          if (prev + 1 >= MAX_SECONDS) {
            handleStop();
            return MAX_SECONDS;
          }
          return prev + 1;
        });
      }, 1000);
    } catch (error) {
      console.error("마이크 권한 실패:", error);
      setErrorMessage("마이크 권한이 필요해요. 브라우저 설정에서 허용해주세요.");
      setStage("idle");
    }
  };

  const handleStop = async () => {
    clearInterval(timerRef.current);

    const recorder = mediaRecorderRef.current;
    if (!recorder || recorder.state === "inactive") return;

    setStage("uploading");

    const audioBlob = await new Promise((resolve) => {
      recorder.addEventListener(
        "stop",
        () => {
          resolve(new Blob(chunksRef.current, { type: "audio/webm" }));
        },
        { once: true }
      );
      recorder.stop();
    });

    try {
      const result = await uploadVoiceEvent(audioBlob);
      onUploaded && onUploaded(result);
      onClose && onClose();
    } catch (error) {
      console.error("음성 업로드 실패:", error);
      setErrorMessage("업로드에 실패했어요. 다시 시도해주세요.");
      setStage("idle");
    }
  };

  const handleCancel = () => {
    clearInterval(timerRef.current);
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    stopStream();
    onClose && onClose();
  };

  const formatTime = (s) => {
    const m = String(Math.floor(s / 60)).padStart(2, "0");
    const sec = String(s % 60).padStart(2, "0");
    return `${m}:${sec}`;
  };

  return (
    <div className="voice-recorder-overlay" onClick={handleCancel}>
      <div className="voice-recorder" onClick={(e) => e.stopPropagation()}>
        {stage === "idle" && (
          <>
            <p className="voice-recorder-title">오늘 하루를 음성으로 남겨보세요</p>
            <p className="voice-recorder-subtitle">최대 1분까지 녹음할 수 있어요</p>
            {errorMessage && <p className="voice-recorder-error">{errorMessage}</p>}
            <button className="voice-recorder-start-btn" onClick={handleStart}>
              🎤 녹음 시작하기
            </button>
            <button className="voice-recorder-cancel-btn" onClick={handleCancel}>
              취소
            </button>
          </>
        )}

        {stage === "permission" && (
          <>
            <p className="voice-recorder-title">마이크 권한을 요청하고 있어요...</p>
            <p className="voice-recorder-subtitle">브라우저 팝업에서 허용을 눌러주세요</p>
          </>
        )}

        {stage === "recording" && (
          <>
            <p className="voice-recorder-title">녹음 중이에요</p>
            <div className="voice-recorder-timer">{formatTime(seconds)}</div>
            <div className="voice-recorder-progress">
              <div
                className="voice-recorder-progress-bar"
                style={{ width: `${(seconds / MAX_SECONDS) * 100}%` }}
              />
            </div>
            <button className="voice-recorder-stop-btn" onClick={handleStop}>
              ■ 녹음 종료
            </button>
          </>
        )}

        {stage === "uploading" && (
          <>
            <p className="voice-recorder-title">저장하는 중이에요...</p>
          </>
        )}
      </div>
    </div>
  );
};

export default VoiceRecorder;