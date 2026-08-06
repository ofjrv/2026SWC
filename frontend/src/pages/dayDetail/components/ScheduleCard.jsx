import React, { useState } from "react";
import { getGoogleConnectUrl } from "../../../api/schedules";

const ScheduleCard = ({ schedules, onAdd }) => {
  const [adding, setAdding] = useState(false);
  const [text, setText] = useState("");
  const [connecting, setConnecting] = useState(false);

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
      // url이 null이면 apiFetch가 401(토큰 만료)을 감지해 이미 로그인 페이지로 보낸 상태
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
