import { ref } from 'vue'
import type { ResumeDiffItem } from '../types/ats'
import type { ResumeState } from '../types/resume'

type Target = Pick<ResumeState, 'summary' | 'projects' | 'workExperience' | 'skills' | 'currentId'>

export function applyDiffItemToStore(store: Target, item: ResumeDiffItem): boolean {
  const { section, before, after, itemId } = item
  if (!after.trim() || after.includes('【请补充')) return false
  if (section === 'summary') {
    if (store.summary !== before) return false
    store.summary = after
  } else if (section === 'skills') {
    if (store.skills.map(s => s.skillName).join('\n') !== before) return false
    const unused = [...store.skills]
    let next = Math.max(store.currentId, ...unused.map(s => s.id + 1))
    store.skills = after.split(/\r?\n/).map(s => s.trim()).filter(Boolean).map(skillName => {
      const i = unused.findIndex(s => s.skillName === skillName)
      return i < 0 ? { id: next++, skillName } : unused.splice(i, 1)[0]
    })
    store.currentId = next
  } else {
    const row = store[section].find(s => s.id === itemId)
    if (!row || row.description !== before) return false
    row.description = after
  }
  return true
}

export function useResumeDiff() {
  const edits = ref<(ResumeDiffItem & { state: 'pending' | 'accepted' | 'rejected' })[]>([])
  function reset(items: ResumeDiffItem[]) {
    edits.value = items.map(item => ({ ...item, state: 'pending' }))
  }
  return { edits, reset }
}
