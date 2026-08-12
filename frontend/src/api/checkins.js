// api/checkins.js
//
// GET    /api/checkins/?start_date=&end_date=   -> 목록 조회
// POST   /api/checkins/                          -> 생성 (오늘 날짜로 자동 지정)
//          body: { mood_level, energy_level, sleep_hours }
// GET    /api/checkins/{date}/                    -> 단건 조회
// PATCH  /api/checkins/{date}/                     -> 수정
//
// mood_level: 5=매우 좋음, 1=매우 안좋음 (백엔드 확정)
// 화면 moodIndex는 0=긍정~4=부정이므로 변환식: mood_level = 5 - moodIndex

import { apiFetch } from "./client";
import { dateKey } from "./mockData"; 

function moodIndexToLevel(moodIndex) {
  return 5 - moodIndex;
}

function moodLevelToIndex(moodLevel) {
  return 5 - moodLevel;
}

function toDateStr(date) {
  return date instanceof Date ? dateKey(date) : date;
}

export async function getCheckin(date) {
  try {
    const data = await apiFetch(`/api/checkins/${toDateStr(date)}/`);
    return {
      moodIndex: moodLevelToIndex(data.mood_level),
      energy: data.energy_level,
      sleepHours: Number(data.sleep_hours),
    };
  } catch (error) {
    return null;
  }
}

export async function getCheckinsInRange(startDate, endDate) {
  const data = await apiFetch(
    `/api/checkins/?start_date=${toDateStr(startDate)}&end_date=${toDateStr(endDate)}`
  );
  const result = {};
  data.forEach((entry) => {
    result[entry.date] = { moodIndex: moodLevelToIndex(entry.mood_level) };
  });
  return result;
}

export async function saveCheckin(date, data) {
  const body = JSON.stringify({
    mood_level: moodIndexToLevel(data.moodIndex),
    energy_level: data.energy,
    sleep_hours: data.sleepHours,
  });

  try {
    const result = await apiFetch(`/api/checkins/`, { method: "POST", body });
    return {
      moodIndex: moodLevelToIndex(result.mood_level),
      energy: result.energy_level,
      sleepHours: Number(result.sleep_hours),
    };
  } catch (error) {
    const result = await apiFetch(`/api/checkins/${toDateStr(date)}/`, {
      method: "PATCH",
      body,
    });
    return {
      moodIndex: moodLevelToIndex(result.mood_level),
      energy: result.energy_level,
      sleepHours: Number(result.sleep_hours),
    };
  }
}