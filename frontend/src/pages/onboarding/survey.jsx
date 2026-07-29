import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import "./survey.scss";
import Footer from "./footer";

// 슬라이더로 남는 항목들 (schedule, sleep 제거함)
const surveyItems = [
  { id: "stranger", title: "낯선 사람과 만날 때", subtitle: "모르는 사람과 자리하면 피곤해요" },
  { id: "weather", title: "날씨가 흐릴 때", subtitle: "흐린 날이면 기분도 우중충해요" },
  { id: "sudden", title: "갑작스러운 일이 생겼을 때", subtitle: "예상 못한 일이 터지면 불안해요" },
];

// 수면시간 선택지 (필요하면 범위 조정하세요)
const sleepHourOptions = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
const ITEM_HEIGHT = 40; // .sleep-wheel li의 height와 반드시 같아야 함

function Survey() {
  const navigate = useNavigate();

  const [values, setValues] = useState(
    surveyItems.reduce((acc, item) => {
      acc[item.id] = 3;
      return acc;
    }, {})
  );

  // 평균 수면시간 상태 (기본값 7)
  const [sleepHours, setSleepHours] = useState(7);
  const [isSleepOpen, setIsSleepOpen] = useState(false);

  const wheelRef = useRef(null);
  const scrollTimeout = useRef(null);

  // 피커를 열 때, 현재 선택된 값 위치로 스크롤 이동
  useEffect(() => {
    if (isSleepOpen && wheelRef.current) {
      const idx = sleepHourOptions.indexOf(sleepHours);
      wheelRef.current.scrollTop = idx * ITEM_HEIGHT;
    }
  }, [isSleepOpen]);

  // 이미 설문을 완료한 사용자가 다시 접근하면 캘린더로 보냄
  useEffect(() => {
    // TODO(백엔드 연결 시): localStorage 대신 서버에서 받은 완료 여부로 판단
    if (localStorage.getItem("surveyCompleted") === "true") {
      navigate("/calendar", { replace: true });
    }
  }, []);

  const handleChange = (id, newValue) => {
    setValues((prev) => ({
      ...prev,
      [id]: Number(newValue),
    }));
  };

  // 스크롤할 때마다 가운데 온 값을 실시간으로 반영
  const handleWheelScroll = () => {
    if (!wheelRef.current) return;
    const scrollTop = wheelRef.current.scrollTop;
    const idx = Math.round(scrollTop / ITEM_HEIGHT);
    const clamped = Math.min(Math.max(idx, 0), sleepHourOptions.length - 1);
    setSleepHours(sleepHourOptions[clamped]);

    // 스크롤이 멈추면 정확히 그 항목 중앙에 딱 맞춰줌 (스냅 보정)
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

  const handleNext = () => {
    console.log({ sleepHours, ...values });

    // TODO(백엔드 연결 시): 아래 localStorage 대신
    // POST /api/accounts/self-diagnosis/ 호출 결과로 대체
    localStorage.setItem("surveyCompleted", "true");

    navigate("/calendar");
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
                  {/* 바깥 클릭하면 닫히게 하는 투명 오버레이 */}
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