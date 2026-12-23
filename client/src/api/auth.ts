import { apiClient } from './http'
import { clearSession } from '../utils/auth'
// ------------------------------------------------------------------ 账号

export interface SessionPayload {
  token: string;
  expiresAt: string;
  username: string;
  role: "user" | "admin";
}

export async function registerAccount(payload: { username: string; password: string; email?: string; inviteCode?: string }) {
  const response = await apiClient.post("/auth/register", payload);
  return response.data as SessionPayload;
}

export async function loginAccount(payload: { username: string; password: string }) {
  const response = await apiClient.post("/auth/login", payload);
  return response.data as SessionPayload;
}

export async function logoutAccount() {
  try {
    await apiClient.post("/auth/logout");
  } finally {
    clearSession();
  }
}

export async function fetchMe() {
  const response = await apiClient.get("/auth/me");
  return response.data as { username: string; role: "user" | "admin"; email: string };
}

export async function changeMyPassword(oldPassword: string, newPassword: string) {
  const response = await apiClient.post("/auth/change-password", { oldPassword, newPassword });
  return response.data as { ok: boolean };
}
