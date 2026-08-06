import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { MOOD_COLORS } from "../../../api/mockData";
import { saveCheckin } from "../../../api/checkins";
import VoiceRecorder from "./VoiceRecorder";

const MoodCheckinCard = ({ date, initialCheckin, onSaved }) => {
  const navigate = useNavigate();
  const [moodIndex, setMoodIndex] = useState(initialCheckin?.moodIndex ?? null);
  const [energy, setEnergy] = useState(initialCheckin?.energy ?? 3);
  const [sleepHours, setSleepHours] = useState(initialCheckin?.sleepHours ?? 7);
  const [voiceNote, setVoiceNote] = useState(initialCheckin?.voiceNote ?? "");
  const [isRecorderOpen, setIsRecorderOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const handleVoiceUploaded = (result) => {
    setVoiceNote(result.transcript || "음성 기록이 저장됐어요");
  };

  const handleSave = async () => {
    if (moodIndex === null) return;
    setSaving(true);
    try {
      const result = await saveCheckin(date, { moodIndex, energy, sleepHours });
      onSaved && onSaved(result);
      navigate("/calendar");
    } catch (error) {
      console.error("체크인 저장 실패:", error);
      alert("체크인 저장에 실패했어요. 다시 시도해주세요.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="card mood-checkin-card">
      <h2>실제 기분 체크인</h2>

      <p className="field-label">오늘 실제 기분</p>
      <div className="mood-picker">
        {MOOD_COLORS.map((m, idx) => (
          <button
            key={m.key}
            className={`mood-option ${moodIndex === idx ? "selected" : ""}`}
            style={{ backgroundColor: m.color }}
            onClick={() => setMoodIndex(idx)}
          >
            <span className="mood-option-label">{m.label}</span>
          </button>
        ))}
      </div>

      <div className="slider-row">
        <div className="slider-field">
          <div className="slider-header">
            <span>에너지</span>
            <span className="slider-value">{energy}</span>
          </div>
          <input
            type="range"
            min="1"
            max="5"
            value={energy}
            onChange={(e) => setEnergy(Number(e.target.value))}
          />
        </div>
        <div className="slider-field">
          <div className="slider-header">
            <span>수면 (시간)</span>
            <span className="slider-value">{sleepHours}h</span>
          </div>
          <input
            type="range"
            min="0"
            max="12"
            step="0.5"
            value={sleepHours}
            onChange={(e) => setSleepHours(Number(e.target.value))}
          />
        </div>
      </div>

      <button className="voice-note-btn" onClick={() => setIsRecorderOpen(true)}>
        <span className="voice-icon">✎</span>
        <div>
          <div className="voice-title">음성 기록</div>
          <div className="voice-subtitle">
            {voiceNote || "오늘 하루를 음성으로 짧게 남겨주세요"}
          </div>
        </div>
      </button>

      <button className="save-btn" onClick={handleSave} disabled={moodIndex === null || saving}>
        {saving ? "저장 중..." : "체크인 저장"}
      </button>

      {isRecorderOpen && (
        <VoiceRecorder
          onClose={() => setIsRecorderOpen(false)}
          onUploaded={handleVoiceUploaded}
        />
      )}
    </section>
  );
};

export default MoodCheckinCard;