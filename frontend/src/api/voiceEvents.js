// api/voiceEvents.js
//
// POST /api/voice-events/  -> multipart/form-data로 audio_file 하나만 보내면 됨
//                              event_date는 서버가 자동으로 오늘 날짜로 지정
//
// 참고: apiFetch(client.js)는 JSON 전용(Content-Type: application/json 고정)이라
// 파일 업로드에는 못 씁니다. 여기서는 fetch를 직접 쓰되 토큰만 수동으로 붙입니다.

const BASE_URL = "http://localhost:8000";

export async function uploadVoiceEvent(audioBlob) {
  const token = localStorage.getItem("accessToken");

  const formData = new FormData();
  formData.append("audio_file", audioBlob, "recording.webm");

  const response = await fetch(`${BASE_URL}/api/voice-events/`, {
    method: "POST",
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: formData,
  });

  if (response.status === 401) {
    localStorage.removeItem("accessToken");
    localStorage.removeItem("refreshToken");
    window.location.href = "/login";
    return null;
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || `업로드 실패 (${response.status})`);
  }

  return response.json();
}