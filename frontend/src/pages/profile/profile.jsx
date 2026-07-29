import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { getSensitivity, saveSensitivity } from "../../api/sensitivity";
import "./profile.scss";

// TODO: 실제 로그인 연동되면 서버/컨텍스트에서 받아온 사용자 정보로 교체
const MOCK_USER = {
  name: "조연우",
  email: "20251031@sungshin.ac.kr",
  joinedAt: "2026. 7. 20.",
};

const SLIDER_CONFIG = [
  { key: "schedule", label: "일정", hint: "갑작스런 일정이 생겼을 때", min: 0, max: 5 },
  { key: "social", label: "대인관계", hint: "낯선 사람과 만날 때", min: 0, max: 5 },
  { key: "weather", label: "날씨", hint: "날씨가 흐릴 때", min: 0, max: 5 },
  { key: "sleep", label: "수면", hint: "평균 수면 시간", min: 0, max: 24 },
];

const Profile = () => {
  const navigate = useNavigate();
  const [sensitivity, setSensitivity] = useState(() => getSensitivity());

  const handleSliderChange = (key, value) => {
    const updated = { ...sensitivity, [key]: value };
    setSensitivity(updated);
    saveSensitivity(updated);
  };

  const handleLogout = () => {
    // TODO: 실제 로그아웃 로직(토큰 삭제 등) 연동
    navigate("/login");
  };

  return (
    <div className="profile-page">
      <header className="profile-header">
        <h1> 👤 profile </h1>
        <button className="logout-icon-btn" onClick={handleLogout} aria-label="로그아웃">
          ⇥
        </button>
      </header>

      <div className="profile-content">
        <p className="section-caption">진단 정보 수정</p>

        <section className="card user-card">
          <div className="user-info-row">
            <div className="avatar">👤</div>
            <div>
              <div className="user-name">{MOCK_USER.name}</div>
              <div className="user-email">✉ {MOCK_USER.email}</div>
            </div>
          </div>
          <div className="user-meta-row">
            <span>📅 가입일 <strong>{MOCK_USER.joinedAt}</strong></span>
            <button className="logout-link" onClick={handleLogout}>
              로그아웃
            </button>
          </div>
        </section>

        <section className="card sensitivity-card">
          <h2>민감도 가중치</h2>
          <p className="sensitivity-desc">각 요인이 당신을 지치게 하는 정도를 조절하세요.</p>

          {SLIDER_CONFIG.map((cfg) => (
            <div className="sensitivity-item" key={cfg.key}>
              <div className="sensitivity-header">
                <span className="sensitivity-label">{cfg.label}</span>
                <span className="sensitivity-hint">{cfg.hint}</span>
              </div>
              <div className="sensitivity-slider-row">
                <span className="range-num">{cfg.min}</span>
                <input
                  type="range"
                  min={cfg.min}
                  max={cfg.max}
                  value={sensitivity[cfg.key]}
                  onChange={(e) => handleSliderChange(cfg.key, Number(e.target.value))}
                />
                <span className="range-num">{cfg.max}</span>
                <span className="range-value">{sensitivity[cfg.key]}</span>
              </div>
            </div>
          ))}
        </section>
      </div>
    </div>
  );
};

export default Profile;
