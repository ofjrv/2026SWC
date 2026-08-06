// api/client.js
//
// 모든 실제 API 호출(로그인 필요한 요청)은 이 파일의 apiFetch를 거쳐서 나가도록 합니다.

const BASE_URL = "http://localhost:8000";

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

  const text = await response.text();
  return text ? JSON.parse(text) : null;
}