import { normalizeApiError, apiClient, getWorkerAuthContext, getUserLlm } from './http'
import type { InterviewSessionMeta, InterviewSessionDetail, InterviewCreateRequest, InterviewReport } from '../types/interview'

const base = '/v1/interviews'
const path = (id: string) => base + '/' + encodeURIComponent(id)
export const listInterviews = async () => (await apiClient.get<InterviewSessionMeta[]>(base)).data
export const getInterview = async (id: string) => (await apiClient.get<InterviewSessionDetail>(path(id))).data
export const deleteInterview = (id: string) => apiClient.delete(path(id))
export const createInterview = async (body: InterviewCreateRequest, signal: AbortSignal) =>
  (await apiClient.post<InterviewSessionDetail>(base, { userLlm: getUserLlm(), ...body }, { signal, timeout: 125000 })).data
export const finishInterview = async (id: string, signal: AbortSignal) =>
  (await apiClient.post<InterviewReport>(path(id) + '/finish', { userLlm: getUserLlm() }, { signal, timeout: 125000 })).data

export type Decision = { action: 'follow_up' | 'next_topic' | 'wrap_up'; topicIndex: number; followUpDepth: number; briefNote: string }
type InterviewEvent = { type: 'decision'; data: Decision } | { type: 'delta'; data: { text: string } } |
  { type: 'done'; data: { turnId: string; status: string; currentTopicIndex: number } }
type Listener = (event: InterviewEvent) => void

export async function parseInterviewSse(stream: ReadableStream<Uint8Array>, emit: Listener) {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      buffer += decoder.decode(value, { stream: !done })
      const frames = buffer.split(/\r?\n\r?\n/)
      buffer = frames.pop() || ''
      for (const frame of frames) {
        const lines = frame.split(/\r?\n/)
        const type = lines.find(s => s.startsWith('event:'))?.slice(6).trim()
        if (type !== 'decision' && type !== 'delta' && type !== 'done') continue
        const data = JSON.parse(lines.filter(s => s.startsWith('data:')).map(s => s.slice(5)).join('\n'))
        emit({ type, data })
        if (type === 'done') return
      }
      if (done) throw new Error('面试流意外中断，请重新载入历史记录')
    }
  } finally { reader.releaseLock() }
}

export async function answerInterview(id: string, answer: string, signal: AbortSignal, emit: Listener) {
  const { serverBase, token, userLlm } = getWorkerAuthContext()
  const response = await fetch(serverBase + '/api' + path(id) + '/turns', {
    method: 'POST', signal, body: JSON.stringify({ answer, userLlm }),
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}) },
  })
  if (!response.ok || !response.body) {
    const error = await response.json().catch(() => ({}))
    throw normalizeApiError(response.status, error, '无法提交回答', response.headers.get('x-request-id') ?? undefined)
  }
  await parseInterviewSse(response.body, emit)
}
