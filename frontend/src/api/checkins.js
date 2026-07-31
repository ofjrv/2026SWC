// api/checkins.js
//
// 백엔드 구조(checkins/views.py, serializers.py, models.py 확인 완료):
//
// GET    /api/checkins/?start_date=&end_date=   -> 목록 조회
// POST   /api/checkins/                          -> 생성 (날짜는 서버가 "오늘"로 자동 지정, mood_level만 받음)
// GET    /api/checkins/{date}/                    -> 단건 조회 (없으면 404)
// PATCH  /api/checkins/{date}/                     -> 수정 (mood_level만)
//
// 주의: CheckinWriteSerializer는 mood_level 하나만 받습니다.
// 화면의 energy/sleepHours/voiceNote는 아직 저장할 서버 필드가 없어서 전송하지 않습니다.
//
// mood_level(1~5) 방향은 코드상 명시되어 있지 않아 "5=매우 좋음, 1=매우 안좋음"으로 가정했습니다.
// 화면 moodIndex는 0=긍정~4=부정이므로 변환식: mood_level = 5 - moodIndex
// (만약 반대로 확인되면 아래 두 변환 함수의 부호만 바꾸면 됩니다.)

import { apiFetch } from "./client";

function moodIndexToLevel(moodIndex) {
  return 5 - moodIndex;
}

function moodLevelToIndex(moodLevel) {
  return 5 - moodLevel;
}

function toDateStr(date) {
  return date instanceof Date ? date.toISOString().slice(0, 10) : date;
}

export async function getCheckin(date) {
  try {
    const data = await apiFetch(`/api/checkins/${toDateStr(date)}/`);
    return {
      moodIndex: moodLevelToIndex(data.mood_level),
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
  const body = JSON.stringify({ mood_level: moodIndexToLevel(data.moodIndex) });

  try {
    const result = await apiFetch(`/api/checkins/`, { method: "POST", body });
    return { moodIndex: moodLevelToIndex(result.mood_level) };
  } catch (error) {
    const result = await apiFetch(`/api/checkins/${toDateStr(date)}/`, {
      method: "PATCH",
      body,
    });
    return { moodIndex: moodLevelToIndex(result.mood_level) };
  }
}