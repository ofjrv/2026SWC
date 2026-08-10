import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getProfile, updateProfile } from "../../api/profile";
import { getModelStatus, retrainModel } from "../../api/mlModel";
import { logout } from "../../api/auth";
import "./profile.scss";

const SLIDER_CONFIG = [
  { key: "schedule", serverKey: "weight_schedule", label: "일정", hint: "갑작스런 일정이 생겼을 때", min: 0, max: 5, step: 1 },
  { key: "social", serverKey: "weight_stranger", label: "대인관계", hint: "낯선 사람과 만날 때", min: 0, max: 5, step: 1 },
  { key: "weather", serverKey: "weight_weather", label: "날씨", hint: "날씨가 흐릴 때", min: 0, max: 5, step: 1 },
  { key: "sleep", serverKey: "sleep_hours_baseline", label: "수면", hint: "평균 수면 시간", min: 0, max: 24, step: 0.5 },
];

const Profile = () => {
  const navigate = useNavigate();

  const [user, setUser] = useState(null);
  const [sensitivity, setSensitivity] = useState({ schedule: 0, social: 0, weather: 0, sleep: 0 });
  const [modelState, setModelState] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [retraining, setRetraining] = useState(false);

  useEffect(() => {
    let ignore = false;

    Promise.all([getProfile(), getModelStatus()])
      .then(([profileData, modelData]) => {
        if (ignore) return;
        setUser({ email: profileData.email, nickname: profileData.nickname });
        setSensitivity({
          schedule: Number(profileData.weight_schedule),
          social: Number(profileData.weight_stranger),
          weather: Number(profileData.weight_weather),
          sleep: profileData.sleep_hours_baseline !== null ? Number(profileData.sleep_hours_baseline) : 7,
        });
        setModelState(modelData);
        setLoading(false);
      })
      .catch((error) => {
        console.error("프로필 조회 실패:", error);
        if (!ignore) setLoading(false);
      });

    return () => {
      ignore = true;
    };
  }, []);

  const handleSliderChange = (key, value) => {
    setSensitivity((prev) => ({ ...prev, [key]: value }));
  };

  const handleSliderCommit = async (cfg) => {
    setSaving(true);
    try {
      await updateProfile({ [cfg.serverKey]: sensitivity[cfg.key] });
    } catch (error) {
      console.error("민감도 저장 실패:", error);
      alert("저장에 실패했어요. 다시 시도해주세요.");
    } finally {
      setSaving(false);
    }
  };

  const handleRetrain = async () => {
    setRetraining(true);
    try {
      const result = await retrainModel();
      setModelState(result);
      alert("예측 모델이 다시 학습됐어요!");
    } catch (error) {
      console.error("재학습 실패:", error);
      alert("재학습에 실패했어요. 다시 시도해주세요.");
    } finally {
      setRetraining(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  if (loading) {
    return (
      <div className="profile-page">
        <header className="profile-header">
          <h1> 👤 profile </h1>
        </header>
        <p style={{ textAlign: "center", padding: "40px 0", color: "#8a7d5c" }}>불러오는 중...</p>
      </div>
    );
  }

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
              <div className="user-name">{user.nickname}</div>
              <div className="user-email">✉ {user.email}</div>
            </div>
          </div>
          <div className="user-meta-row">
            <span>{saving ? "저장 중..." : ""}</span>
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
                  step={cfg.step}
                  value={sensitivity[cfg.key]}
                  onChange={(e) => handleSliderChange(cfg.key, Number(e.target.value))}
                  onMouseUp={() => handleSliderCommit(cfg)}
                  onTouchEnd={() => handleSliderCommit(cfg)}
                />
                <span className="range-num">{cfg.max}</span>
                <span className="range-value">{sensitivity[cfg.key]}</span>
              </div>
            </div>
          ))}
        </section>

        {modelState && (
          <section className="card model-state-card">
            <h2>내 예측 학습 상태</h2>
            <p className="model-state-desc">
              체크인 {modelState.checkins_used_count}개로 학습됐어요 (개인화{" "}
              {Math.round(modelState.warm_ratio * 100)}%)
            </p>
            <div className="model-state-bar">
              <div
                className="model-state-bar-fill"
                style={{ width: `${modelState.warm_ratio * 100}%` }}
              />
            </div>
            {modelState.last_trained_at && (
              <p className="model-state-date">
                마지막 학습: {new Date(modelState.last_trained_at).toLocaleDateString("ko-KR")}
              </p>
            )}
            <button className="retrain-btn" onClick={handleRetrain} disabled={retraining}>
              {retraining ? "학습 중..." : "내 데이터로 다시 학습하기"}
            </button>
          </section>
        )}
      </div>
    </div>
  );
};

export default Profile;