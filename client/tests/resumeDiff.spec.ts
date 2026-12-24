import { expect, it } from 'vitest'
import { applyDiffItemToStore } from '../src/composables/useResumeDiff'
import type { ResumeDiffItem } from '../src/types/ats'

it.each(['summary', 'skills', 'projects', 'workExperience'] as const)('只更新 %s 并拒绝旧版本', section => {
  const rows = () => [1, 2].map(id => ({ id, description: '旧' }))
  const store = { summary: '旧', skills: [{id:1, skillName:'旧'}], currentId:3, projects: rows(), workExperience: rows() }
  const expected = structuredClone(store)
  if (section === 'summary') expected.summary = '新'
  else if (section === 'skills') { expected.skills = [{id:3, skillName:'新'}]; expected.currentId++ }
  else expected[section][1].description = '新'
  const apply = () => applyDiffItemToStore(store as Parameters<typeof applyDiffItemToStore>[0],
    { section, before:'旧', after:'新', itemId:2 } as ResumeDiffItem)
  expect(apply()).toBe(true)
  expect(store).toEqual(expected)
  expect(apply()).toBe(false)
})
