import React, { useEffect, useMemo, useState } from "react";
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

  const [prediction, setPrediction] = useState(undefined); // undefined: 로딩중, null: 없음
  const [checkin, setCheckin] = useState(undefined);
  const [schedules, setSchedules] = useState([]);

  useEffect(() => {
    let ignore = false;

    getPrediction(date)
      .then((result) => {
        if (!ignore) setPrediction(result);
      })
      .catch(() => {
        if (!ignore) setPrediction(null);
      });

    getCheckin(date).then((result) => {
      if (!ignore) setCheckin(result);
    });

    // TODO: schedules.js도 아직 localStorage 기반 mock 함수라 여기서는 동기 호출로 남겨둠
    // (일정 기능은 다음 연동 단계에서 처리 예정)
    setSchedules(getSchedules(date));

    return () => {
      ignore = true;
    };
  }, [date]);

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
