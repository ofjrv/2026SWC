// src/api/schedules.js
// 날짜별 일정 조회/추가

import { dateKey, readStore, writeStore } from "./mockData";

const SCHEDULES_KEY = "moodapp_schedules";

export const getSchedules = (date) => {
  const store = readStore(SCHEDULES_KEY);
  return store[dateKey(date)] || [];
};

export const addSchedule = (date, text) => {
  const store = readStore(SCHEDULES_KEY);
  const key = dateKey(date);
  store[key] = [...(store[key] || []), text];
  writeStore(SCHEDULES_KEY, store);
  return store[key];
};