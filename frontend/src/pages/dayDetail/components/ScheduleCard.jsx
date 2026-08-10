import React, { useState } from "react";
import { getGoogleConnectUrl } from "../../../api/schedules";

const ScheduleCard = ({ schedules, onAdd, onUpdate, onDelete }) => {
  const [adding, setAdding] = useState(false);
  const [text, setText] = useState("");
  const [connecting, setConnecting] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editingText, setEditingText] = useState("");

  const handleAdd = () => {
    if (!text.trim()) return;
    onAdd && onAdd(text.trim());
    setText("");
    setAdding(false);
  };

  const handleConnectGoogle = async () => {
    setConnecting(true);
    try {
      const url = await getGoogleConnectUrl();
      if (url) {
        window.location.href = url;
      }
    } catch (error) {
      console.error("구글 캘린더 연동 요청 실패:", error);
      alert("구글 캘린더 연동에 실패했어요. 잠시 후 다시 시도해주세요.");
    } finally {
      setConnecting(false);
    }
  };

  const startEdit = (schedule) => {
    setEditingId(schedule.id);
    setEditingText(schedule.title);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditingText("");
  };

  const saveEdit = () => {
    if (!editingText.trim()) return;
    onUpdate && onUpdate(editingId, editingText.trim());
    cancelEdit();
  };

  const handleDelete = (id) => {
    if (window.confirm("이 일정을 삭제할까요?")) {
      onDelete && onDelete(id);
    }
  };

  return (
    <section className="card schedule-card">
      <h2>일정</h2>

      <button
        className="primary-btn google-connect-btn"
        onClick={handleConnectGoogle}
        disabled={connecting}
      >
        {connecting ? "연결 중..." : "구글 캘린더 연동"}
      </button>

      {schedules.length === 0 && !adding && <p className="empty-text">등록된 일정이 없어요</p>}

      {schedules.length > 0 && (
        <ul className="schedule-list">
          {schedules.map((s) => (
            <li key={s.id} className="schedule-item">
              {editingId === s.id ? (
                <div className="edit-schedule-row">
                  <input
                    autoFocus
                    value={editingText}
                    onChange={(e) => setEditingText(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && saveEdit()}
                  />
                  <button onClick={saveEdit}>저장</button>
                  <button onClick={cancelEdit}>취소</button>
                </div>
              ) : (
                <div className="schedule-item-row">
                  <span className="schedule-title">{s.title}</span>
                  {s.source === "manual" && (
                    <div className="schedule-item-actions">
                      <button onClick={() => startEdit(s)} aria-label="수정">
                        ✎
                      </button>
                      <button onClick={() => handleDelete(s.id)} aria-label="삭제">
                        🗑
                      </button>
                    </div>
                  )}
                  {s.source === "google" && <span className="schedule-source-badge">구글</span>}
                </div>
              )}
            </li>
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