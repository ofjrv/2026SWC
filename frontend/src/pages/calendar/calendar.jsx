import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import PredictionModal from "./components/predictionModal";
import { MOOD_COLORS, dateKey, isSameDay } from "../../api/mockData";
import { getCheckin } from "../../api/checkins";
import { getPrediction } from "../../api/prediction";
import "./calendar.scss";

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

// 해당 월을 앞뒤 달의 날짜로 채워 6주(42칸) 그리드를 만든다
const buildMonthGrid = (year, month) => {
  const firstDay = new Date(year, month, 1);
  const lastDay = new Date(year, month + 1, 0);
  const startWeekday = firstDay.getDay();

  const cells = [];

  // 이전 달 채우기
  for (let i = startWeekday - 1; i >= 0; i--) {
    const d = new Date(year, month, -i);
    cells.push({ date: d, inMonth: false });
  }
  // 이번 달
  for (let d = 1; d <= lastDay.getDate(); d++) {
    cells.push({ date: new Date(year, month, d), inMonth: true });
  }
  // 다음 달 채우기 (42칸 맞추기)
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

  const year = viewDate.getFullYear();
  const month = viewDate.getMonth();
  const cells = useMemo(() => buildMonthGrid(year, month), [year, month]);

  const goPrevMonth = () => setViewDate(new Date(year, month - 1, 1));
  const goNextMonth = () => setViewDate(new Date(year, month + 1, 1));

  const handleDateClick = (date) => {
    // 미래 날짜는 아직 예측/체크인 대상이 아니므로 막는다
    if (date > today && !isSameDay(date, today)) return;
    setSelectedDate(date);
  };

  const closeModal = () => setSelectedDate(null);

  // 모달 안에서 예측을 생성/저장하면 캘린더 색상도 갱신되도록 트리거
  const handleDataChanged = () => setRefreshTick((t) => t + 1);

  const getCellColor = (date) => {
    const checkin = getCheckin(date);
    if (checkin && typeof checkin.moodIndex === "number") {
      return MOOD_COLORS[checkin.moodIndex].color;
    }
    const prediction = getPrediction(date);
    if (prediction && typeof prediction.moodIndex === "number") {
      return MOOD_COLORS[prediction.moodIndex].color;
    }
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
            const color = getCellColor(date);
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
