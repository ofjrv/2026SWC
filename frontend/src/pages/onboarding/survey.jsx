import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import "./survey.scss";
import Footer from "./footer";
import { apiFetch } from "../../api/client";

// 슬라이더로 남는 항목들
const surveyItems = [
  { id: "stranger", title: "낯선 사람과 만날 때", subtitle: "모르는 사람과 자리하면 피곤해요" },
  { id: "weather", title: "날씨가 흐릴 때", subtitle: "흐린 날이면 기분도 우중충해요" },
  { id: "sudden", title: "갑작스러운 일이 생겼을 때", subtitle: "예상 못한 일이 터지면 불안해요" },
];

// 수면시간 선택지
const sleepHourOptions = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
const ITEM_HEIGHT = 40;

function Survey() {
  const navigate = useNavigate();

  const [values, setValues] = useState(
    surveyItems.reduce((acc, item) => {
      acc[item.id] = 3;
      return acc;
    }, {})
  );

  const [sleepHours, setSleepHours] = useState(7);
  const [isSleepOpen, setIsSleepOpen] = useState(false);

  const wheelRef = useRef(null);
  const scrollTimeout = useRef(null);

  useEffect(() => {
    if (isSleepOpen && wheelRef.current) {
      const idx = sleepHourOptions.indexOf(sleepHours);
      wheelRef.current.scrollTop = idx * ITEM_HEIGHT;
    }
  }, [isSleepOpen]);

  // ⚠️ 여기 있던 "이미 완료했으면 자동으로 캘린더로 보내는" useEffect는 삭제했어요.
  // 이제 이 판단은 login.jsx에서 서버(self_diagnosis_completed 값)로 하고 있어서
  // survey.jsx는 그냥 "들어오면 보여준다"만 하면 됩니다.

  const handleChange = (id, newValue) => {
    setValues((prev) => ({
      ...prev,
      [id]: Number(newValue),
    }));
  };

  const handleWheelScroll = () => {
    if (!wheelRef.current) return;
    const scrollTop = wheelRef.current.scrollTop;
    const idx = Math.round(scrollTop / ITEM_HEIGHT);
    const clamped = Math.min(Math.max(idx, 0), sleepHourOptions.length - 1);
    setSleepHours(sleepHourOptions[clamped]);

    clearTimeout(scrollTimeout.current);
    scrollTimeout.current = setTimeout(() => {
      if (wheelRef.current) {
        wheelRef.current.scrollTo({ top: clamped * ITEM_HEIGHT, behavior: "smooth" });
      }
    }, 100);
  };

  const handlePrev = () => {
    navigate("/login");
  };

  const handleNext = async () => {
    try {
      await apiFetch("/api/accounts/self-diagnosis/", {
        method: "POST",
        body: JSON.stringify({
          weight_schedule: values.sudden,    
          weight_stranger: values.stranger,
          weight_weather: values.weather,
          sleep_hours_baseline: sleepHours,
        }),
      });


      navigate("/calendar");
    } catch (error) {
      console.error("자가진단 저장 실패:", error);
      alert("저장에 실패했어요. 다시 시도해주세요.");
    }
  };

  return (
    <div className="survey-page">
      <div className="survey-header">
        <h1>무엇이 당신을 지치게 하나요?</h1>
        <p>해당하는 항목을 선택하고, 강도를 조절하세요.</p>
      </div>

      <div className="survey-list">
        {/* 평균 수면시간 카드 */}
        <div className="survey-card sleep-card">
          <div className="survey-card-text">
            <h2>평균 수면 시간</h2>
            <p>평균 수면 시간을 입력해주세요</p>
          </div>

          <div className="sleep-input-row">
            <div className="sleep-picker-wrapper">
              <button
                type="button"
                className="sleep-value-box"
                onClick={() => setIsSleepOpen((prev) => !prev)}
              >
                {sleepHours}
              </button>

              {isSleepOpen && (
                <>
                  <div className="sleep-overlay" onClick={() => setIsSleepOpen(false)} />

                  <div className="sleep-picker">
                    <div
                      className="sleep-wheel"
                      ref={wheelRef}
                      onScroll={handleWheelScroll}
                    >
                      <div className="sleep-wheel-highlight" />
                      <ul>
                        {sleepHourOptions.map((hour) => (
                          <li
                            key={hour}
                            className={hour === sleepHours ? "selected" : ""}
                            onClick={() => {
                              setSleepHours(hour);
                              const idx = sleepHourOptions.indexOf(hour);
                              wheelRef.current.scrollTo({
                                top: idx * ITEM_HEIGHT,
                                behavior: "smooth",
                              });
                            }}
                          >
                            {hour}
                          </li>
                        ))}
                      </ul>
                    </div>

                    <button
                      type="button"
                      className="sleep-confirm"
                      onClick={() => setIsSleepOpen(false)}
                    >
                      확인
                    </button>
                  </div>
                </>
              )}
            </div>
            <span className="sleep-unit">시간</span>
          </div>
        </div>

        {/* 나머지 슬라이더 카드들 */}
        {surveyItems.map((item) => (
          <div className="survey-card" key={item.id}>
            <div className="survey-card-text">
              <h2>{item.title}</h2>
              <p>{item.subtitle}</p>
            </div>

            <div className="survey-slider-row">
              <span className="survey-slider-label">약함</span>
              <input
                type="range"
                min="1"
                max="5"
                step="1"
                value={values[item.id]}
                onChange={(e) => handleChange(item.id, e.target.value)}
                className="survey-slider"
              />
              <span className="survey-slider-label">강함</span>
              <span className="survey-slider-value">{values[item.id]}</span>
            </div>
          </div>
        ))}
      </div>

      <Footer prevLabel="이전" nextLabel="다음" onPrev={handlePrev} onNext={handleNext} />
    </div>
  );
}

export default Survey;