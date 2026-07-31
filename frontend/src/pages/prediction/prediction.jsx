import React, { useEffect, useState } from "react";
import { MOOD_COLORS } from "../../api/mockData";
import { getPrediction, generatePrediction } from "../../api/prediction";
import "./prediction.scss";

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

const Prediction = () => {
  const today = new Date();
  const [prediction, setPrediction] = useState(undefined); // undefined: 로딩중, null: 없음
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let ignore = false;
    getPrediction(today)
      .then((result) => {
        if (!ignore) setPrediction(result);
      })
      .catch(() => {
        if (!ignore) setPrediction(null);
      });
    return () => {
      ignore = true;
    };
  }, []);

  const handleGenerate = async () => {
    setLoading(true);
    try {
      const result = await generatePrediction(today);
      setPrediction(result);
    } catch (error) {
      console.error("예측 생성 실패:", error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="prediction-page">
      <header className="prediction-page-header">
        <h1>📈 prediction</h1>
      </header>

      <div className="prediction-page-content">
        <p className="date-label">
          {today.getMonth() + 1}월 {today.getDate()}일 {WEEKDAYS[today.getDay()]}요일
        </p>

        <section className="card prediction-card">
          <h2>오늘의 감정 예측</h2>

          {prediction === undefined && <p className="loading-text">불러오는 중...</p>}

          {prediction === null && (
            <div className="empty-state">
              <p>이 날짜의 예측이 아직 없어요</p>
              <button className="generate-btn" onClick={handleGenerate} disabled={loading}>
                {loading ? "예측 생성 중..." : "예측 생성하기"}
              </button>
            </div>
          )}

          {prediction && (
            <>
              <div className="mood-row">
                {MOOD_COLORS.map((m, idx) => (
                  <span
                    key={m.key}
                    className={`mood-swatch ${idx === prediction.moodIndex ? "selected" : ""}`}
                    style={{ backgroundColor: m.color }}
                  />
                ))}
              </div>

              <p className="section-label">오늘의 근거</p>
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

              <button className="suggestion-btn">{prediction.suggestion}</button>
            </>
          )}
        </section>
      </div>
    </div>
  );
};

export default Prediction;
