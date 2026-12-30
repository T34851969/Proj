import { createPinia, disposePinia, setActivePinia, type Pinia } from 'pinia'
import { nextTick } from 'vue'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createProfile, fetchProfile, listProfiles, updateProfile } from '../src/api/agentAPI'
import { resumeTemplate } from '../src/data/resumeDataTemplate'
import { useProfileStore } from '../src/store/useProfileStore'
import { useResumeStore } from '../src/store/useResumeStore'
import type { ProfileDetail } from '../src/types/profile'
import { saveSession } from '../src/utils/auth'

vi.mock('../src/api/agentAPI', () => ({
  createProfile: vi.fn(),
  fetchProfile: vi.fn(),
  listProfiles: vi.fn(),
  removeProfile: vi.fn(),
  updateProfile: vi.fn(),
}))

vi.mock('ant-design-vue', () => ({
  message: { error: vi.fn(), success: vi.fn(), warning: vi.fn() },
}))

const cloudProfile: ProfileDetail = {
  id: 'cloud-profile',
  name: '云端档案',
  remark: '',
  createdAt: '2026-01-01T00:00:00Z',
  updatedAt: '2026-01-01T00:00:00Z',
  data: {
    ...resumeTemplate,
    personalInfo: { ...resumeTemplate.personalInfo, name: '云端姓名' },
    summary: '云端原文',
  },
}

let pinia: Pinia

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers()
  localStorage.clear()
  pinia = createPinia()
  setActivePinia(pinia)
  vi.mocked(listProfiles).mockResolvedValue([cloudProfile])
  vi.mocked(fetchProfile).mockResolvedValue(cloudProfile)
  vi.mocked(updateProfile).mockResolvedValue(cloudProfile)
})

afterEach(() => {
  disposePinia(pinia)
  vi.useRealTimers()
  vi.restoreAllMocks()
})

function signIn() {
  saveSession('test-session', { username: 'test-user', role: 'user' })
}

it('云端详情读取失败时保留本机草稿，自动保存和立即保存都不写云端', async () => {
  signIn()
  vi.spyOn(console, 'error').mockImplementation(() => {})
  vi.mocked(fetchProfile).mockRejectedValueOnce(new Error('暂时无法读取云端档案'))
  const profiles = useProfileStore()
  const resume = useResumeStore()
  resume.updatePersonalInfo({ name: '本机姓名' })

  await profiles.ensureReady()
  await vi.advanceTimersByTimeAsync(101)
  resume.updateSummary('本机新编辑')
  await nextTick()
  await vi.advanceTimersByTimeAsync(801)
  await profiles.flushSave()

  expect(updateProfile).not.toHaveBeenCalled()
  expect(profiles.activeProfileId).toBeNull()
  expect(profiles.saveState).toBe('error')
  expect(resume.personalInfo.name).toBe('本机姓名')
  expect(JSON.parse(localStorage.getItem('resumeData')!).summary).toBe('本机新编辑')
})

it('重新选择读取失败的档案后，只保存成功载入之后的编辑', async () => {
  signIn()
  vi.spyOn(console, 'error').mockImplementation(() => {})
  vi.mocked(fetchProfile).mockRejectedValueOnce(new Error('暂时无法读取云端档案'))
  const profiles = useProfileStore()
  const resume = useResumeStore()
  resume.updateSummary('本机草稿')

  await profiles.ensureReady()
  await profiles.switchProfile(cloudProfile.id)

  expect(fetchProfile).toHaveBeenCalledTimes(2)
  expect(profiles.activeProfileId).toBe(cloudProfile.id)
  expect(resume.summary).toBe('云端原文')
  expect(updateProfile).not.toHaveBeenCalled()

  resume.updateSummary('云端档案的新编辑')
  await nextTick()
  await vi.advanceTimersByTimeAsync(801)

  expect(updateProfile).toHaveBeenCalledExactlyOnceWith(cloudProfile.id, {
    data: expect.objectContaining({ summary: '云端档案的新编辑' }),
  })
})

it('从本机切换到云端时，详情载入前不会把本机草稿立即保存到云端', async () => {
  const profiles = useProfileStore()
  const resume = useResumeStore()
  await profiles.ensureReady()
  resume.updateSummary('本机草稿')
  await nextTick()

  signIn()
  let finishFetch!: (profile: ProfileDetail) => void
  vi.mocked(fetchProfile).mockReturnValueOnce(new Promise(resolve => { finishFetch = resolve }))
  const loading = profiles.ensureReady()
  await nextTick()
  expect(fetchProfile).toHaveBeenCalledWith(cloudProfile.id)

  await profiles.flushSave()
  expect(updateProfile).not.toHaveBeenCalled()

  finishFetch(cloudProfile)
  await loading
  await vi.advanceTimersByTimeAsync(801)
  expect(profiles.activeProfileId).toBe(cloudProfile.id)
  expect(resume.summary).toBe('云端原文')
  expect(updateProfile).not.toHaveBeenCalled()
})

it('排队中的保存始终写入生成快照时的档案', async () => {
  signIn()
  const profiles = useProfileStore()
  const resume = useResumeStore()
  await profiles.ensureReady()
  await vi.advanceTimersByTimeAsync(101)

  let finishSave!: (profile: ProfileDetail) => void
  vi.mocked(updateProfile).mockReturnValueOnce(new Promise(resolve => { finishSave = resolve }))
  resume.updateSummary('老档案的第一笔编辑')
  await nextTick()
  await vi.advanceTimersByTimeAsync(801)

  resume.updateSummary('老档案的第二笔编辑')
  await nextTick()
  await vi.advanceTimersByTimeAsync(801)
  const newProfile = { ...cloudProfile, id: 'new-profile', name: '副本' }
  vi.mocked(createProfile).mockResolvedValueOnce(newProfile)
  expect(await profiles.saveAsNew(newProfile.name)).toBe(true)

  finishSave(cloudProfile)
  await vi.advanceTimersByTimeAsync(0)

  expect(profiles.activeProfileId).toBe(newProfile.id)
  expect(updateProfile).toHaveBeenCalledTimes(2)
  expect(updateProfile).toHaveBeenNthCalledWith(2, cloudProfile.id, {
    data: expect.objectContaining({ summary: '老档案的第二笔编辑' }),
  })
})
