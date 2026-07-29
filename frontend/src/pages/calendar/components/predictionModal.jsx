import React, { useState } from "react";
import { MOOD_COLORS, isSameDay } from "../../../api/mockData";
import { getPrediction, generatePrediction } from "../../../api/prediction";
import "./predictionModal.scss";

const formatDateTitle = (date) => {
  const weekdays = ["일", "월", "화", "수", "목", "금", "토"];
  return `${date.getMonth() + 1}월 ${date.getDate()}일 ${weekdays[date.getDay()]}요일`;
};

const PredictionModal = ({ date, onClose, onChange, onGoRecord }) => {
  const [prediction, setPrediction] = useState(() => getPrediction(date));
  const [loading, setLoading] = useState(false);

  const today = new Date();
  const isToday = isSameDay(date, today);

  const handleGenerate = async () => {
    setLoading(true);
    // 실제로는 서버 예측 API 호출로 대체될 부분
    await new Promise((r) => setTimeout(r, 400));
    const result = generatePrediction(date);
    setPrediction(result);
    setLoading(false);
    onChange && onChange();
  };

  return (
    <div className="prediction-modal-backdrop" onClick={onClose}>
      <div className="prediction-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <span>{formatDateTitle(date)}</span>
          <button className="close-btn" onClick={onClose} aria-label="닫기">
            ×
          </button>
        </div>

        {!prediction && (
          <div className="empty-state">
            <p>
              {isToday
                ? "이 날짜의 예측이 아직 없어요"
                : "이 날짜엔 생성된 예측이 없어요"}
            </p>
            {isToday && (
              <button className="generate-btn" onClick={handleGenerate} disabled={loading}>
                {loading ? "예측 생성 중..." : "예측 생성하기"}
              </button>
            )}
          </div>
        )}

        {prediction && (
          <div className="prediction-result">
            <p className="section-title">오늘의 기분 예측</p>
            <div className="mood-row">
              {MOOD_COLORS.map((m, idx) => (
                <span
                  key={m.key}
                  className={`mood-swatch ${idx === prediction.moodIndex ? "selected" : ""}`}
                  style={{ backgroundColor: m.color }}
                />
              ))}
            </div>

            <div className="reason-grid">
              <div className="reason-item">
                <span className="reason-icon">☂</span>
                <div>
                  <div className="reason-label">날씨</div>
                  <div className="reason-value">
                    {prediction.weather} · 영향 {prediction.weatherImpact}
                  </div>
                </div>
              </div>
              <div className="reason-item">
                <span className="reason-icon">▢</span>
                <div>
                  <div className="reason-label">일정</div>
                  <div className="reason-value">{prediction.scheduleLoad}</div>
                </div>
              </div>
              <div className="reason-item">
                <span className="reason-icon">☾</span>
                <div>
                  <div className="reason-label">수면</div>
                  <div className="reason-value">{prediction.sleepHours}시간</div>
                </div>
              </div>
              <div className="reason-item">
                <span className="reason-icon">◫</span>
                <div>
                  <div className="reason-label">요일</div>
                  <div className="reason-value">{prediction.dayLabel}</div>
                </div>
              </div>
            </div>

            <p className="prediction-message">{prediction.message}</p>

            <p className="suggestion-text">{prediction.suggestion}</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default PredictionModal;
