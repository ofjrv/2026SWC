import React, { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import EmotionPredictionCard from "./components/EmotionPredictionCard";
import MoodCheckinCard from "./components/MoodCheckinCard";
import ScheduleCard from "./components/ScheduleCard";
import { getPrediction } from "../../api/prediction";
import { getCheckin } from "../../api/checkins";
import { getSchedules, addSchedule, updateSchedule, deleteSchedule } from "../../api/schedules";
import "./dayDetail.scss";

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

const DayDetail = () => {
  const navigate = useNavigate();
  const { date: dateParam } = useParams();
  const date = useMemo(() => (dateParam ? new Date(dateParam) : new Date()), [dateParam]);

  const [prediction, setPrediction] = useState(undefined);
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

  const handleAddSchedule = async (text) => {
    try {
      const updated = await addSchedule(date, text);
      setSchedules(updated);
    } catch (error) {
      console.error("일정 추가 실패:", error);
      alert("일정 추가에 실패했어요. 다시 시도해주세요.");
    }
  };

    const handleUpdateSchedule = async (id, newTitle) => {
    try {
      const updated = await updateSchedule(date, id, newTitle);
      setSchedules(updated);
    } catch (error) {
      console.error("일정 수정 실패:", error);
      alert("일정 수정에 실패했어요. 다시 시도해주세요.");
    }
  };

  const handleDeleteSchedule = async (id) => {
    try {
      const updated = await deleteSchedule(date, id);
      setSchedules(updated);
    } catch (error) {
      console.error("일정 삭제 실패:", error);
      alert("일정 삭제에 실패했어요. 다시 시도해주세요.");
    }
  };

  return (
    <div className="day-detail-page">
      <header className="day-detail-header">
        <button className="back-btn" onClick={() => navigate("/calendar")} aria-label="뒤로가기">
          ‹
        </button>
        <h1>
          {date.getMonth() + 1}월 {date.getDate()}일 {WEEKDAYS[date.getDay()]}요일
        </h1>
      </header>

      <EmotionPredictionCard prediction={prediction} />

      <MoodCheckinCard date={date} initialCheckin={checkin} onSaved={setCheckin} />

      <ScheduleCard
      schedules={schedules}
      onAdd={handleAddSchedule}
      onUpdate={handleUpdateSchedule}
      onDelete={handleDeleteSchedule}
      />
    </div>
  );
};

export default DayDetail;