// api/profile.js
//
// GET   /api/accounts/profile/  -> { email, nickname, weight_schedule, weight_stranger, weight_weather, sleep_hours_baseline }
// PATCH /api/accounts/profile/  -> 위 필드 중 일부만 보내도 수정 가능 (email은 read-only)
//
// 참고: 가입일(date_joined)은 이 API가 안 줘서 화면에서 뺐습니다.
// 필요하면 백엔드에 ProfileSerializer fields에 date_joined 추가 요청하면 됩니다.

import { apiFetch } from "./client";

export async function getProfile() {
  return apiFetch("/api/accounts/profile/");
}

// data는 { nickname?, weight_schedule?, weight_stranger?, weight_weather?, sleep_hours_baseline? } 중 일부만
export async function updateProfile(data) {
  return apiFetch("/api/accounts/profile/", {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}