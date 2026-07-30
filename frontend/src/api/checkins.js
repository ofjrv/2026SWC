// src/api/checkins.js
// 실제 기분 체크인 저장/조회

import { dateKey, readStore, writeStore } from "./mockData";

const CHECKINS_KEY = "moodapp_checkins";

export const getCheckin = (date) => {
  const store = readStore(CHECKINS_KEY);
  return store[dateKey(date)] || null;
};

export const getAllCheckins = () => readStore(CHECKINS_KEY);

export const saveCheckin = (date, checkin) => {
  const store = readStore(CHECKINS_KEY);
  store[dateKey(date)] = { ...checkin, updatedAt: new Date().toISOString() };
  writeStore(CHECKINS_KEY, store);
  return store[dateKey(date)];
};