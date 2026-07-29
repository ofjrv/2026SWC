// src/api/mockData.js
// 감정 색상 팔레트 + 날짜 관련 공용 유틸

// 긍정(0) -> 부정(4) 순서
export const MOOD_COLORS = [
  { key: "positive", label: "긍정", color: "#3E6951" },
  { key: "good", label: "좋음", color: "#98B475" },
  { key: "neutral", label: "보통", color: "#E6D7A8" },
  { key: "low", label: "저하", color: "#E9967A" },
  { key: "negative", label: "부정", color: "#CD5C5C" },
];

export const dateKey = (date) => {
  const d = date instanceof Date ? date : new Date(date);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
};

export const isSameDay = (a, b) => dateKey(a) === dateKey(b);

// localStorage 공용 read/write (각 api 파일에서 재사용)
export const readStore = (storageKey) => {
  try {
    const raw = localStorage.getItem(storageKey);
    return raw ? JSON.parse(raw) : {};
  } catch (e) {
    console.error("store read error", e);
    return {};
  }
};

export const writeStore = (storageKey, data) => {
  try {
    localStorage.setItem(storageKey, JSON.stringify(data));
  } catch (e) {
    console.error("store write error", e);
  }
};