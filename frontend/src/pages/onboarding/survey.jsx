import { useState } from "react";
import { useNavigate } from "react-router-dom"; // 추가
import "./survey.scss";

// 항목 데이터 (제목, 서브텍스트)
// TODO: 실제 문구로 교체 / 서버에서 받아오는 구조라면 여기 대신 API 연동
const surveyItems = [
  { id: "schedule", title: "일정이 너무 많을 때", subtitle: "하루 일정이 빽빽하면 지쳐요" },
  { id: "stranger", title: "낯선 사람과 만날 때", subtitle: "모르는 사람과 자리하면 피곤해요" },
  { id: "weather", title: "날씨가 흐릴 때", subtitle: "흐린 날이면 기분도 우중충해요" },
  { id: "sleep", title: "수면이 부족할 때", subtitle: "잠을 못 자면 무기력해요" },
  { id: "sudden", title: "갑작스러운 일이 생겼을 때", subtitle: "예상 못한 일이 터지면 불안해요" },
];

function Survey() {
    const navigate = useNavigate(); // 추가

  // 각 항목의 강도 값 (1~5), 초기값은 일단 3(중간)으로 설정
  // TODO: 초기값을 몇으로 할지 팀 논의 후 결정
  const [values, setValues] = useState(
    surveyItems.reduce((acc, item) => {
      acc[item.id] = 3;
      return acc;
    }, {})
  );

  const handleChange = (id, newValue) => {
    setValues((prev) => ({
      ...prev,
      [id]: Number(newValue),
    }));
  };

  const handlePrev = () => {
    navigate("/login");
  };

  const handleNext = () => {
     console.log(values);
     navigate("/calendar"); 
  };

  return (
    <div className="survey-page">
      {/* 상단 타이틀 영역 */}
      <div className="survey-header">
        {/* TODO: 질문 문구 */}
        <h1>무엇이 당신을 지치게 하나요?</h1>
        {/* TODO: 안내 문구 */}
        <p>해당하는 항목을 선택하고, 강도를 조절하세요.</p>
      </div>

      {/* 항목 리스트 */}
      <div className="survey-list">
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

              {/* 현재 값 숫자 표시 */}
              <span className="survey-slider-value">{values[item.id]}</span>
            </div>
          </div>
        ))}
      </div>

      {/* 하단 이전/다음 버튼 */}
      <div className="survey-footer">
        <button type="button" className="survey-prev" onClick={handlePrev}>
          {/* TODO: 아이콘(‹) 넣기 */}
          이전
        </button>
        <button type="button" className="survey-next" onClick={handleNext}>
          다음
          {/* TODO: 아이콘(›) 넣기 */}
        </button>
      </div>
    </div>
  );
}

export default Survey;