import React, { useEffect, useState } from "react";
import { getPrediction, generatePrediction } from "../../../api/prediction";
import { getSchedules } from "../../../api/schedules";
import { MOOD_COLORS } from "../../../api/mockData";
import "./predictionModal.scss";

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

function formatKoreanDate(date) {
  return `${date.getMonth() + 1}월 ${date.getDate()}일 ${WEEKDAYS[date.getDay()]}요일`;
}

const PredictionModal = ({ date, onClose, onChange, onGoRecord }) => {
  const [prediction, setPrediction] = useState(undefined);
  const [schedules, setSchedules] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let ignore = false;
    setPrediction(undefined);
    setSchedules([]);

    getPrediction(date)
      .then((result) => {
        if (!ignore) setPrediction(result);
      })
      .catch(() => {
        if (!ignore) setPrediction(null);
      });

    getSchedules(date)
      .then((result) => {
        if (!ignore) setSchedules(result);
      })
      .catch((error) => {
        console.error("일정 조회 실패:", error);
      });

    return () => {
      ignore = true;
    };
  }, [date]);

  const handleGenerate = async () => {
    setLoading(true);
    try {
      const result = await generatePrediction(date);
      setPrediction(result);
      onChange && onChange();
    } catch (error) {
      console.error("예측 생성 실패:", error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="prediction-modal-backdrop" onClick={onClose}>
      <div className="prediction-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <span>{formatKoreanDate(date)}</span>
          <button type="button" className="close-btn" onClick={onClose} aria-label="닫기">
            ✕
          </button>
        </div>

        {prediction === undefined && (
          <div className="empty-state">
            <p>불러오는 중...</p>
          </div>
        )}

        {prediction === null && (
          <div className="empty-state">
            <p>이 날짜의 예측이 아직 없어요</p>
            <button className="generate-btn" onClick={handleGenerate} disabled={loading}>
              {loading ? "예측 생성 중..." : "예측 생성하기"}
            </button>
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

            <p className="section-title">일정</p>
            {schedules.length === 0 ? (
              <p className="schedule-empty">등록된 일정이 없어요</p>
            ) : (
              <ul className="schedule-list">
                {schedules.map((title, idx) => (
                  <li key={idx}>{title}</li>
                ))}
              </ul>
            )}

            <p className="prediction-message">{prediction.message}</p>

            <button className="suggestion-text" onClick={onGoRecord}>
              {prediction.suggestion}
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default PredictionModal;