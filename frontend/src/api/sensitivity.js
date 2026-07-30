// src/api/sensitivity.js
// 서베이에서 설정한 민감도 가중치를 저장/조회
// 프로필 화면에서 자유롭게 수정 가능

const SENSITIVITY_KEY = "moodapp_sensitivity";

// 서베이 응답이 아직 없을 때 쓰는 기본값
const DEFAULT_SENSITIVITY = {
  schedule: 3, // 일정 (0~5)
  social: 5, // 대인관계 (0~5)
  weather: 2, // 날씨 (0~5)
  sleep: 7, // 수면 (0~24, 평균 수면 시간 기준)
};

export const getSensitivity = () => {
  try {
    const raw = localStorage.getItem(SENSITIVITY_KEY);
    return raw ? { ...DEFAULT_SENSITIVITY, ...JSON.parse(raw) } : DEFAULT_SENSITIVITY;
  } catch (e) {
    console.error("sensitivity read error", e);
    return DEFAULT_SENSITIVITY;
  }
};

export const saveSensitivity = (sensitivity) => {
  try {
    localStorage.setItem(SENSITIVITY_KEY, JSON.stringify(sensitivity));
  } catch (e) {
    console.error("sensitivity write error", e);
  }
  return sensitivity;
};