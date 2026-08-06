// api/schedules.js
//
// 백엔드 구조(schedules/models.py, serializers.py 확인 완료):
//
// GET    /api/schedules/?start_date=&end_date=  -> 목록 조회
// POST   /api/schedules/                          -> 생성 (title, start_at, end_at 필수)
// GET    /api/schedules/{id}/                     -> 상세 조회
// PATCH  /api/schedules/{id}/                     -> 수정
// DELETE /api/schedules/{id}/                     -> 삭제
// GET    /api/schedules/oauth/google/connect/     -> 구글 캘린더 연동 시작 (JSON { url })
//
// 참고: start_at/end_at은 날짜+시간(datetime) 필드입니다.
// 지금 화면(ScheduleCard)엔 시간 입력 UI가 없어서, 일단 "종일"(00:00~23:59)로 고정해서 보냅니다.
// 나중에 시작/종료 시간을 직접 입력받고 싶으면 addSchedule 호출부에서 시간 값을 받아 여기 넘기면 됩니다.

import { apiFetch } from "./client";

function toDateStr(date) {
  return date instanceof Date ? date.toISOString().slice(0, 10) : date;
}

// 특정 날짜의 일정 목록을 제목(문자열) 배열로 반환 (기존 ScheduleCard UI와 호환)
export async function getSchedules(date) {
  const dateStr = toDateStr(date);
  const data = await apiFetch(`/api/schedules/?start_date=${dateStr}&end_date=${dateStr}`);
  return data.map((item) => item.title);
}

// 특정 날짜에 종일 일정 추가. 추가 후 그 날짜의 전체 목록(제목 배열)을 다시 반환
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

// 구글 캘린더 연동 인증 URL을 받아온다. 리다이렉트(302)가 아니라 JSON 응답이므로,
// 받은 url로 이동시키는 건 호출부(버튼 클릭 핸들러)에서 window.location.href로 처리한다.
// (window.location.href로 직접 이 엔드포인트를 호출하면 Authorization 헤더를 실을 수 없어서
// 인증이 안 된 요청으로 막히기 때문에, fetch로 먼저 호출해 url만 꺼내온다.)
export async function getGoogleConnectUrl() {
  const data = await apiFetch(`/api/schedules/oauth/google/connect/`);
  return data?.url ?? null;
}