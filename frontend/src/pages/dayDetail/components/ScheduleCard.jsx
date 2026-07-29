import React, { useState } from "react";

const ScheduleCard = ({ schedules, onAdd }) => {
  const [adding, setAdding] = useState(false);
  const [text, setText] = useState("");

  const handleAdd = () => {
    if (!text.trim()) return;
    onAdd && onAdd(text.trim());
    setText("");
    setAdding(false);
  };

  return (
    <section className="card schedule-card">
      <h2>일정</h2>

      {schedules.length === 0 && !adding && <p className="empty-text">등록된 일정이 없어요</p>}

      {schedules.length > 0 && (
        <ul className="schedule-list">
          {schedules.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ul>
      )}

      {adding ? (
        <div className="add-schedule-row">
          <input
            autoFocus
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleAdd()}
            placeholder="일정을 입력하세요"
          />
          <button onClick={handleAdd}>추가</button>
        </div>
      ) : (
        <button className="add-schedule-btn" onClick={() => setAdding(true)}>
          + 일정 추가
        </button>
      )}
    </section>
  );
};

export default ScheduleCard;
