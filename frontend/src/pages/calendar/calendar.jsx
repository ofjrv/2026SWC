import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import PredictionModal from "./components/predictionModal";
import { MOOD_COLORS, dateKey, isSameDay } from "../../api/mockData";
import { getCheckinsInRange } from "../../api/checkins";
import { getMonthlyPredictions } from "../../api/prediction";
import "./calendar.scss";

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

const buildMonthGrid = (year, month) => {
  const firstDay = new Date(year, month, 1);
  const lastDay = new Date(year, month + 1, 0);
  const startWeekday = firstDay.getDay();

  const cells = [];
  for (let i = startWeekday - 1; i >= 0; i--) {
    const d = new Date(year, month, -i);
    cells.push({ date: d, inMonth: false });
  }
  for (let d = 1; d <= lastDay.getDate(); d++) {
    cells.push({ date: new Date(year, month, d), inMonth: true });
  }
  while (cells.length % 7 !== 0 || cells.length < 42) {
    const last = cells[cells.length - 1].date;
    cells.push({ date: new Date(last.getFullYear(), last.getMonth(), last.getDate() + 1), inMonth: false });
  }
  return cells;
};

const Calendar = () => {
  const navigate = useNavigate();
  const today = useMemo(() => new Date(), []);
  const [viewDate, setViewDate] = useState(new Date(today.getFullYear(), today.getMonth(), 1));
  const [selectedDate, setSelectedDate] = useState(null);
  const [refreshTick, setRefreshTick] = useState(0);

  // 예측/체크인 데이터를 미리 다 불러와서 { [dateStr]: { moodIndex } } 형태로 저장
  const [predictionsMap, setPredictionsMap] = useState({});
  const [checkinsMap, setCheckinsMap] = useState({});
  const [loading, setLoading] = useState(true);

  const year = viewDate.getFullYear();
  const month = viewDate.getMonth();
  const cells = useMemo(() => buildMonthGrid(year, month), [year, month]);

  useEffect(() => {
    let ignore = false;
    setLoading(true);

    const monthStart = new Date(year, month, 1);
    const monthEnd = new Date(year, month + 1, 0);

    Promise.all([
      getMonthlyPredictions(year, month + 1), // 백엔드 month는 1~12
      getCheckinsInRange(monthStart, monthEnd),
    ])
      .then(([predictions, checkins]) => {
        if (!ignore) {
          setPredictionsMap(predictions);
          setCheckinsMap(checkins);
          setLoading(false);
        }
      })
      .catch((error) => {
        console.error("캘린더 데이터 로딩 실패:", error);
        if (!ignore) setLoading(false);
      });

    return () => {
      ignore = true;
    };
  }, [year, month, refreshTick]);

  const goPrevMonth = () => setViewDate(new Date(year, month - 1, 1));
  const goNextMonth = () => setViewDate(new Date(year, month + 1, 1));

  const handleDateClick = (date) => {
    if (date > today && !isSameDay(date, today)) return;
    setSelectedDate(date);
  };

  const closeModal = () => setSelectedDate(null);
  const handleDataChanged = () => setRefreshTick((t) => t + 1);

  const getCellColor = (date) => {
    const key = dateKey(date);
    // 실제 기록(체크인)이 있으면 그걸 우선, 없으면 예측값 사용
    const checkin = checkinsMap[key];
    if (checkin) return MOOD_COLORS[checkin.moodIndex].color;

    const prediction = predictionsMap[key];
    if (prediction) return MOOD_COLORS[prediction.moodIndex].color;

    return null;
  };

  return (
    <div className="calendar-page">
      <h1 className="page-title">📅 calendar</h1>
      <div className="calendar-card">
        <div className="calendar-header">
          <button className="nav-arrow" onClick={goPrevMonth} aria-label="이전 달">
            ‹
          </button>
          <h2>{year}년 {month + 1}월</h2>
          <button className="nav-arrow" onClick={goNextMonth} aria-label="다음 달">
            ›
          </button>
        </div>

        <div className="calendar-grid">
          {WEEKDAYS.map((w, i) => (
            <div
              key={w}
              className={`weekday-label ${i === 0 ? "sunday" : ""} ${i === 6 ? "saturday" : ""}`}
            >
              {w}
            </div>
          ))}

          {cells.map(({ date, inMonth }) => {
            const color = loading ? null : getCellColor(date);
            const isToday = isSameDay(date, today);
            const isFuture = date > today && !isToday;

            return (
              <button
                key={dateKey(date)}
                className={[
                  "day-cell",
                  !inMonth && "outside-month",
                  isToday && "is-today",
                  isFuture && "is-future",
                ].filter(Boolean).join(" ")}
                style={color ? { backgroundColor: color } : undefined}
                onClick={() => handleDateClick(date)}
                disabled={isFuture}
              >
                {date.getDate()}
              </button>
            );
          })}
        </div>
      </div>

      <div className="mood-legend">
        <span className="legend-label">긍정</span>
        {MOOD_COLORS.map((m) => (
          <span key={m.key} className="legend-dot" style={{ backgroundColor: m.color }} />
        ))}
        <span className="legend-label">부정</span>
      </div>

      <button className="record-button" onClick={() => navigate("/day/" + dateKey(today))}>
        기록하기
      </button>

      {selectedDate && (
        <PredictionModal
          date={selectedDate}
          onClose={closeModal}
          onChange={handleDataChanged}
          onGoRecord={() => {
            closeModal();
            navigate("/day/" + dateKey(selectedDate));
          }}
        />
      )}
    </div>
  );
};

export default Calendar;
