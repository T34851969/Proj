import { expect, it } from 'vitest'
import { resumeTemplate } from '../src/data/resumeDataTemplate'
import { normalizeApiError } from '../src/api/http'
import { applyGeneratedResumeData, buildGenerateRequestFromStore } from '../src/utils/resumeMapper'
import type { ResumeState } from '../src/types/resume'

it('组装生成请求并排除设置、头像与本地 ID', () => {
  const state = structuredClone(resumeTemplate) as ResumeState
  state.skills = [{id: 42, skillName:'Vue3'}]
  state.personalInfo.applicationPosition = '开发工程师'
  state.agentConfig.targetRole = ''
  const request = buildGenerateRequestFromStore(state)
  expect(request.targetRole).toBe('开发工程师')
  expect(request.skillsText).toBe('Vue3')
  expect(request).not.toHaveProperty('avatar')
  const result = applyGeneratedResumeData(state)
  expect(result).not.toHaveProperty('agentConfig')
  expect(result.currentId).toBeGreaterThan(42)
  expect(result.skills).not.toBe(state.skills)
})

it('兼容原 HTTP 状态码并保留业务错误和追踪 ID', () => {
  const error = normalizeApiError(409, {code:'STALE_SESSION', detail:'重新加载', requestId:'abc'})
  expect(error.code).toBe(409)
  expect(error.businessCode).toBe('STALE_SESSION')
  expect(error.detail).toBe('重新加载')
  expect(error.requestId).toBe('abc')
  expect(normalizeApiError(422, {detail: []}).message).toContain('输入格式')
})
