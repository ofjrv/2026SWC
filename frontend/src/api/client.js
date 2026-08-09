// api/client.js
//
// 모든 실제 API 호출(로그인 필요한 요청)은 이 파일의 apiFetch를 거쳐서 나가도록 합니다.
//
// 토큰 자동 재발급 로직 포함:
// - 요청이 401로 실패하면, refresh 토큰으로 자동 재발급 시도
// - 백엔드가 ROTATE_REFRESH_TOKENS=True라서, 재발급 시 access/refresh 둘 다 새로 받아 저장
// - 재발급 성공하면 원래 요청을 새 토큰으로 다시 시도
// - 재발급도 실패하면 로그인 페이지로 이동

const BASE_URL = "http://localhost:8000";

// 여러 요청이 동시에 401을 맞아도 재발급은 한 번만 일어나도록 공유 Promise로 관리
let refreshPromise = null;

async function refreshAccessToken() {
  if (refreshPromise) return refreshPromise; // 이미 진행 중이면 그 결과를 같이 기다림

  refreshPromise = (async () => {
    const refreshToken = localStorage.getItem("refreshToken");
    if (!refreshToken) return null;

    try {
      const response = await fetch(`${BASE_URL}/api/accounts/token/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh: refreshToken }),
      });

      if (!response.ok) return null;

      const data = await response.json();
      localStorage.setItem("accessToken", data.access);
      // ROTATE_REFRESH_TOKENS=True라서 새 refresh 토큰도 같이 옴
      if (data.refresh) {
        localStorage.setItem("refreshToken", data.refresh);
      }
      return data.access;
    } catch (error) {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

function logoutAndRedirect() {
  localStorage.removeItem("accessToken");
  localStorage.removeItem("refreshToken");
  window.location.href = "/login";
}

async function rawFetch(path, options, token) {
  return fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });
}

export async function apiFetch(path, options = {}) {
  const token = localStorage.getItem("accessToken");
  let response = await rawFetch(path, options, token);

  // 401이면 토큰 재발급 시도 후 한 번만 재시도
  if (response.status === 401) {
    const newToken = await refreshAccessToken();

    if (!newToken) {
      logoutAndRedirect();
      return null;
    }

    response = await rawFetch(path, options, newToken);

    // 재시도했는데도 401이면 완전히 실패한 것으로 처리
    if (response.status === 401) {
      logoutAndRedirect();
      return null;
    }
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    console.error("서버 에러 상세:", errorData);
    throw new Error(errorData.detail || JSON.stringify(errorData) || `요청 실패 (${response.status})`);
  }

  const text = await response.text();
  return text ? JSON.parse(text) : null;
}