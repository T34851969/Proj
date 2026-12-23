import { apiClient } from './http'
import type { ProfileDetail, ProfileMeta, ProfileSnapshot } from "../types/profile";
// ------------------------------------------------------------------ 简历档案

export async function listProfiles() {
  const response = await apiClient.get("/profiles");
  return response.data as ProfileMeta[];
}

export async function createProfile(payload: { name: string; remark?: string; data: ProfileSnapshot }) {
  const response = await apiClient.post("/profiles", payload);
  return response.data as ProfileDetail;
}

export async function fetchProfile(id: string) {
  const response = await apiClient.get(`/profiles/${id}`);
  return response.data as ProfileDetail;
}

export async function updateProfile(
  id: string,
  payload: { name?: string; remark?: string; data?: ProfileSnapshot }
) {
  const response = await apiClient.put(`/profiles/${id}`, payload);
  return response.data as ProfileDetail;
}

export async function removeProfile(id: string) {
  const response = await apiClient.delete(`/profiles/${id}`);
  return response.data as { removed: boolean };
}
