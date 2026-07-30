import React, { useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import EmotionPredictionCard from "./components/EmotionPredictionCard";
import MoodCheckinCard from "./components/MoodCheckinCard";
import ScheduleCard from "./components/ScheduleCard";
import { getPrediction } from "../../api/prediction";
import { getCheckin } from "../../api/checkins";
import { getSchedules, addSchedule } from "../../api/schedules";
import "./dayDetail.scss";

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

const DayDetail = () => {
  const navigate = useNavigate();
  const { date: dateParam } = useParams();
  const date = useMemo(() => (dateParam ? new Date(dateParam) : new Date()), [dateParam]);

  const [prediction] = useState(() => getPrediction(date));
  const [checkin, setCheckin] = useState(() => getCheckin(date));
  const [schedules, setSchedules] = useState(() => getSchedules(date));

  const handleAddSchedule = (text) => {
    const updated = addSchedule(date, text);
    setSchedules(updated);
  };

  return (
    <div className="day-detail-page">
      <header className="day-detail-header">
        <button className="back-btn" onClick={() => navigate(-1)} aria-label="뒤로가기">
          ‹
        </button>
        <h1>
          {date.getMonth() + 1}월 {date.getDate()}일 {WEEKDAYS[date.getDay()]}요일
        </h1>
      </header>

      <EmotionPredictionCard prediction={prediction} />

      <MoodCheckinCard date={date} initialCheckin={checkin} onSaved={setCheckin} />

      <ScheduleCard schedules={schedules} onAdd={handleAddSchedule} />
    </div>
  );
};

export default DayDetail;
