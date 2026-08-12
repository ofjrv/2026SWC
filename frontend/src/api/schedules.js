// api/schedules.js
//
// GET    /api/schedules/?start_date=&end_date=  -> 목록 조회
// POST   /api/schedules/                          -> 생성
// GET    /api/schedules/{id}/                     -> 상세 조회
// PATCH  /api/schedules/{id}/                     -> 수정
// DELETE /api/schedules/{id}/                     -> 삭제
//
// 참고: start_at/end_at은 날짜+시간(datetime) 필드입니다.
// 화면엔 시간 입력 UI가 없어서 "종일"(00:00~23:59)로 고정해서 보냅니다.
//
// 구글 연동으로 들어온 일정(source: "google")은 서버가 수정/삭제를 막습니다
// (ScheduleDetailView._ensure_manual). 그런 항목은 화면에서 수정/삭제 버튼을 숨깁니다.

import { apiFetch } from "./client";
import { dateKey } from "./mockData";

function toDateStr(date) {
  return date instanceof Date ? dateKey(date) : date;
}

// 특정 날짜의 일정 목록을 { id, title, source } 배열로 반환
export async function getSchedules(date) {
  const dateStr = toDateStr(date);
  const data = await apiFetch(`/api/schedules/?start_date=${dateStr}&end_date=${dateStr}`);
  return data.map((item) => ({ id: item.id, title: item.title, source: item.source }));
}

// 특정 날짜에 종일 일정 추가. 추가 후 그 날짜의 전체 목록을 다시 반환
export async function addSchedule(date, text) {
  const dateStr = toDateStr(date);

  await apiFetch(`/api/schedules/`, {
    method: "POST",
    body: JSON.stringify({
      title: text,
      start_at: `${dateStr}T00:00:00`,
      end_at: `${dateStr}T23:59:59`,
    }),
  });

  return getSchedules(date);
}

// 일정 제목 수정. 수정 후 그 날짜의 전체 목록을 다시 반환
export async function updateSchedule(date, id, newTitle) {
  await apiFetch(`/api/schedules/${id}/`, {
    method: "PATCH",
    body: JSON.stringify({ title: newTitle }),
  });

  return getSchedules(date);
}

// 일정 삭제. 삭제 후 그 날짜의 전체 목록을 다시 반환
export async function deleteSchedule(date, id) {
  await apiFetch(`/api/schedules/${id}/`, { method: "DELETE" });
  return getSchedules(date);
}

export async function getGoogleConnectUrl() {
  const data = await apiFetch("/api/schedules/oauth/google/connect/");
  return data ? data.url : null;
}