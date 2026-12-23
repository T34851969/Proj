import { apiClient, getUserLlm } from './http'
import type { GeneratedResumeData, GeneratedResumeResponse, ResumeGenerateRequest } from '../types/agent'
export async function generateResume(payload: ResumeGenerateRequest) {
  const userLlm = getUserLlm();
  const response = await apiClient.post("/generate-resume", userLlm ? { ...payload, userLlm } : payload);
  return response.data as GeneratedResumeResponse;
}

export async function exportResumeDocx(payload: GeneratedResumeData) {
  const response = await apiClient.post("/export-resume/docx", payload, {
    responseType: "blob",
  });
  return response.data as Blob;
}
