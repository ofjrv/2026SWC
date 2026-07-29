// src/api/prediction.js
// 날씨/일정/수면 등을 종합해 감정을 예측하는 (임시) 규칙 기반 로직
// 추후 실제 모델/서버 예측 API로 교체 예정

import { dateKey, readStore, writeStore } from "./mockData";

const PREDICTIONS_KEY = "moodapp_predictions";

export const getPrediction = (date) => {
  const store = readStore(PREDICTIONS_KEY);
  return store[dateKey(date)] || null;
};

export const getAllPredictions = () => readStore(PREDICTIONS_KEY);

const WEATHER_OPTIONS = [
  { label: "맑음", impact: "낮음", weight: 0 },
  { label: "흐림", impact: "보통", weight: 1 },
  { label: "비", impact: "큼", weight: 2 },
];

const generateReasonSet = (date) => {
  const d = date instanceof Date ? date : new Date(date);
  const day = d.getDay(); // 0 일요일 ~ 6 토요일
  const isWeekend = day === 0 || day === 6;

  // 날짜 기반 시드로 살짝 결정론적인 랜덤을 만들어 새로고침해도 값이 유지되게 함
  const seed = d.getFullYear() * 372 + d.getMonth() * 31 + d.getDate();
  const rand = (n) => (seed * 9301 + 49297 * n) % 233280 / 233280;

  const weather = WEATHER_OPTIONS[Math.floor(rand(1) * WEATHER_OPTIONS.length)];
  const sleepHours = Math.round((5 + rand(2) * 4) * 2) / 2; // 5.0 ~ 9.0, 0.5 단위
  const scheduleLoad = rand(3) < 0.33 ? "여유" : rand(3) < 0.66 ? "보통" : "많음";

  return {
    weather,
    sleepHours,
    scheduleLoad,
    dayLabel: isWeekend ? "주말" : "평일",
  };
};

const scoreToMoodIndex = (score) => {
  // score 낮을수록 긍정(0), 높을수록 부정(4)
  if (score <= 0.2) return 0;
  if (score <= 0.45) return 1;
  if (score <= 0.65) return 2;
  if (score <= 0.85) return 3;
  return 4;
};

const buildMessage = ({ weather, sleepHours, scheduleLoad }) => {
  const parts = [];
  if (weather.label !== "맑음") {
    parts.push(`${weather.label} 날씨 영향으로 기분이 다소 가라앉을 수 있어요.`);
  }
  if (sleepHours < 6.5) {
    parts.push(`수면 시간이 ${sleepHours}시간으로 부족해 컨디션에 영향을 줄 수 있어요.`);
  }
  if (scheduleLoad === "많음") {
    parts.push(`오늘은 일정이 많아 피로가 쌓이기 쉬워요.`);
  }
  if (parts.length === 0) {
    parts.push(`특별한 부담 요인이 없어 평온한 하루가 예상돼요.`);
  }
  return parts.join(" ");
};

const buildSuggestion = (moodIndex) => {
  if (moodIndex >= 3) return "따뜻한 차 한 잔 어때요?";
  if (moodIndex === 2) return "짧은 산책으로 기분 전환해보는 건 어때요?";
  return "오늘의 컨디션을 잘 유지해보세요!";
};

export const generatePrediction = (date) => {
  const reasons = generateReasonSet(date);
  const score =
    (reasons.weather.weight / 2) * 0.4 +
    (reasons.sleepHours < 7 ? (7 - reasons.sleepHours) / 3 : 0) * 0.35 +
    (reasons.scheduleLoad === "많음" ? 1 : reasons.scheduleLoad === "보통" ? 0.4 : 0) * 0.25;

  const moodIndex = scoreToMoodIndex(score);

  const prediction = {
    moodIndex,
    weather: reasons.weather.label,
    weatherImpact: reasons.weather.impact,
    sleepHours: reasons.sleepHours,
    scheduleLoad: reasons.scheduleLoad,
    dayLabel: reasons.dayLabel,
    message: buildMessage(reasons),
    suggestion: buildSuggestion(moodIndex),
    generatedAt: new Date().toISOString(),
  };

  const store = readStore(PREDICTIONS_KEY);
  store[dateKey(date)] = prediction;
  writeStore(PREDICTIONS_KEY, store);

  return prediction;
};