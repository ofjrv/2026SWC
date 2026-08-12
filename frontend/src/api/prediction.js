// api/prediction.js
//
// 백엔드 실제 구조(predictions/views.py, presentation.py 확인 완료):
//
// GET /api/predictions/monthly/?year=&month=
//   -> [ { date, final_score(0~100 숫자) }, ... ]
//
// GET /api/predictions/daily/?date=
//   -> {
//        date,
//        mood_level: "매우 좋음"|"좋음"|"보통"|"안좋음"|"매우 안좋음" (문자열!),
//        comment, action,
//        reasons: { weather, sleep, schedule, day_of_week } 각각 { label, impact }
//      }
//
// 화면(MOOD_COLORS)은 0=긍정 ~ 4=부정 순서의 인덱스(moodIndex)를 쓰므로 변환이 필요합니다.

import { apiFetch } from "./client";
import { dateKey } from "./mockData";

// 백엔드 mood_level(문자열) -> 화면 moodIndex(0~4, 0=긍정)
const MOOD_LABEL_TO_INDEX = {
  "매우 좋음": 0,
  "좋음": 1,
  "보통": 2,
  "안좋음": 3,
  "매우 안좋음": 4,
};

// 월간 조회는 final_score(0~100 숫자)만 주므로, 백엔드 score_to_mood_level과 동일한 기준으로 직접 변환
function scoreToMoodIndex(score) {
  const s = Number(score);
  if (s < 20) return 4; // 매우 안좋음
  if (s < 40) return 3; // 안좋음
  if (s < 60) return 2; // 보통
  if (s < 80) return 1; // 좋음
  return 0; // 매우 좋음
}

// "6.5시간" -> "6.5" / "정보 없음" -> "정보 없음" (그대로 유지)
function stripHourSuffix(label) {
  if (!label) return label;
  return label.endsWith("시간") ? label.slice(0, -1 * "시간".length) : label;
}

function transformDaily(data) {
  return {
    date: data.date,
    moodIndex: MOOD_LABEL_TO_INDEX[data.mood_level] ?? 2,
    weather: data.reasons.weather.label,
    weatherImpact: data.reasons.weather.impact,
    scheduleLoad: data.reasons.schedule.label,
    sleepHours: stripHourSuffix(data.reasons.sleep.label),
    dayLabel: data.reasons.day_of_week.label,
    message: data.comment,
    suggestion: data.action,
  };
}

// 캘린더 월간 뷰용: { [date]: { moodIndex } } 형태로 반환
export async function getMonthlyPredictions(year, month) {
  const data = await apiFetch(`/api/predictions/monthly/?year=${year}&month=${month}`);
  const result = {};
  data.forEach((entry) => {
    result[entry.date] = { moodIndex: scoreToMoodIndex(entry.final_score) };
  });
  return result;
}

// 특정 날짜 예측 조회 (get_or_calculate_prediction이 없으면 계산까지 해줌)
export async function getPrediction(date) {
  const dateStr = date instanceof Date ? dateKey(date): date;
  const data = await apiFetch(`/api/predictions/daily/?date=${dateStr}`);
  return transformDaily(data);
}

// "예측 생성하기" 버튼: 서버가 daily GET 시점에 알아서 계산/저장하므로 동일 호출로 처리
export async function generatePrediction(date) {
  return getPrediction(date);
}