// api/mlModel.js
//
// GET  /api/ml-models/status/   -> 내 예측 모델 학습 상태 조회
// POST /api/ml-models/retrain/  -> 내 데이터로 모델 재학습 트리거
//
// 응답: { last_trained_at, checkins_used_count, blend_weight, cold_ratio, warm_ratio }
// warm_ratio가 높을수록 "내 실제 기록"에 기반한 개인화된 예측 비중이 높다는 뜻

import { apiFetch } from "./client";

export async function getModelStatus() {
  return apiFetch("/api/ml-models/status/");
}

export async function retrainModel() {
  return apiFetch("/api/ml-models/retrain/", { method: "POST" });
}