// api/auth.js
import { apiFetch } from "./client";

export async function logout() {
  const refreshToken = localStorage.getItem("refreshToken");

  try {
    await apiFetch("/api/accounts/logout/", {
      method: "POST",
      body: JSON.stringify({ refresh: refreshToken }),
    });
  } catch (error) {
    console.error("로그아웃 요청 실패:", error);
  } finally {
    // 서버 요청 성공/실패와 무관하게 로컬 토큰은 항상 지움
    localStorage.removeItem("accessToken");
    localStorage.removeItem("refreshToken");
  }
}