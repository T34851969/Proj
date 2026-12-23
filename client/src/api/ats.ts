import { apiClient, getUserLlm } from './agentAPI'
import type { ResumeDiagnoseRequest, ResumeDiagnoseResponse, ResumeTailorRequest, ResumeTailorResponse } from '../types/ats'

export async function diagnoseResume(payload: ResumeDiagnoseRequest) {
  return (await apiClient.post<ResumeDiagnoseResponse>('/v1/resume/diagnose', {
    userLlm: getUserLlm(), ...payload,
  })).data
}

export async function tailorResume(payload: ResumeTailorRequest) {
  return (await apiClient.post<ResumeTailorResponse>('/v1/resume/tailor', {
    userLlm: getUserLlm(), ...payload,
  }, { timeout: 240000 })).data
}
