import React from "react";
import { MOOD_COLORS } from "../../../api/mockData";

const EmotionPredictionCard = ({ prediction }) => {
  return (
    <section className="card emotion-prediction-card">
      <h2>감정 예측</h2>

      {!prediction && (
        <div className="empty-state">
          <p>이 날짜의 예측이 아직 없어요</p>
        </div>
      )}

      {prediction && (
        <div className="mood-row">
          {MOOD_COLORS.map((m, idx) => (
            <span
              key={m.key}
              className={`mood-swatch ${idx === prediction.moodIndex ? "selected" : ""}`}
              style={{ backgroundColor: m.color }}
            />
          ))}
        </div>
      )}
    </section>
  );
};

export default EmotionPredictionCard;
