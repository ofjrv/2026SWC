// api/client.js
//
// 모든 실제 API 호출(로그인 필요한 요청)은 이 파일의 apiFetch를 거쳐서 나가도록 합니다.
// 이유:
//   1. Authorization 헤더(토큰)를 매번 손으로 안 써도 되게
//   2. 401(토큰 만료) 에러를 한 곳에서 공통으로 처리하기 위해

const BASE_URL = "http://localhost:8000";

// 인증이 필요한 API 요청 공통 함수
// path 예시: "/api/predictions/monthly/?year=2026&month=7"
export async function apiFetch(path, options = {}) {
  const token = localStorage.getItem("accessToken");

  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });

  // 토큰 만료/미인증 -> 로그인 페이지로 보내기
  if (response.status === 401) {
    localStorage.removeItem("accessToken");
    localStorage.removeItem("refreshToken");
    window.location.href = "/login";
    return null;
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || `요청 실패 (${response.status})`);
  }

  // 204 No Content 등 본문이 없는 응답 처리
  const text = await response.text();
  return text ? JSON.parse(text) : null;
}