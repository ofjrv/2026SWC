import React, { useEffect, useState } from "react";
import { getPrediction, generatePrediction } from "../../../api/prediction";
import { MOOD_COLORS, dateKey } from "../../../api/mockData";
import "./predictionModal.scss";

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

function formatKoreanDate(date) {
  return `${date.getMonth() + 1}월 ${date.getDate()}일 ${WEEKDAYS[date.getDay()]}요일`;
}

const PredictionModal = ({ date, onClose, onChange, onGoRecord }) => {
  const [prediction, setPrediction] = useState(undefined); // undefined: 로딩중, null: 없음
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let ignore = false;
    setPrediction(undefined);

    getPrediction(date)
      .then((result) => {
        if (!ignore) setPrediction(result);
      })
      .catch(() => {
        if (!ignore) setPrediction(null);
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
    <div className="prediction-modal-overlay" onClick={onClose}>
      <div className="prediction-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>{formatKoreanDate(date)}</h2>
          <button type="button" className="modal-close" onClick={onClose}>
            ✕
          </button>
        </div>

        <div className="modal-body">
          {prediction === undefined && <p className="modal-loading">불러오는 중...</p>}

          {prediction === null && (
            <>
              <p className="modal-empty">이 날짜의 예측이 아직 없어요</p>
              <button type="button" className="modal-generate-btn" onClick={handleGenerate} disabled={loading}>
                {loading ? "예측 생성 중..." : "예측 생성하기"}
              </button>
            </>
          )}

          {prediction && (
            <>
              <span
                className="modal-mood-dot"
                style={{ backgroundColor: MOOD_COLORS[prediction.moodIndex].color }}
              />
              <p className="modal-tip">{prediction.message}</p>
              <button type="button" className="modal-detail-btn" onClick={onGoRecord}>
                자세히 보기
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default PredictionModal;
