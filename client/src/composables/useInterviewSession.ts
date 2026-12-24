import { computed, onBeforeUnmount, ref } from 'vue'
import { message } from 'ant-design-vue'
import * as api from '../api/interview'
import type { InterviewSessionDetail, InterviewSessionMeta, InterviewCreateRequest } from '../types/interview'

export function useInterviewSession() {
  const session = ref<InterviewSessionDetail>()
  const history = ref<InterviewSessionMeta[]>([])
  const drawer = ref(false)
  const pending = ref('')
  const reply = ref('')
  const decision = ref<api.Decision>()
  const last = computed(() => decision.value ?? session.value?.turns.slice(-1)[0])
  const transcript = computed(() => [
    ...(session.value?.turns ?? []),
    ...(pending.value ? [{ role: 'user' as const, content: pending.value }] : []),
    ...(reply.value ? [{ role: 'assistant' as const, content: reply.value }] : []),
  ])
  let controller: AbortController | undefined
  function stop() { controller?.abort() }
  onBeforeUnmount(stop)
  async function run(task: (signal: AbortSignal) => Promise<void>) {
    if (controller) return false
    const current = new AbortController()
    controller = current
    try {
      await task(current.signal)
      return !current.signal.aborted
    } catch (e) {
      if (!current.signal.aborted) message.error((e as Error).message)
      return false
    } finally {
      pending.value = reply.value = ''
      decision.value = undefined
      controller = undefined
    }
  }
  const start = (params: InterviewCreateRequest) => run(async signal => {
    session.value = await api.createInterview(params, signal)
  })
  const answer = (text: string) => run(async signal => {
    const id = session.value!.id
    pending.value = text
    try {
      await api.answerInterview(id, text, signal, event => {
        if (event.type === 'decision') decision.value = event.data
        if (event.type === 'delta') reply.value += event.data.text
      })
    } finally { session.value = await api.getInterview(id) }
  })
  const finish = () => run(async signal => {
    const detail = session.value!
    detail.report = await api.finishInterview(detail.id, signal)
    detail.status = 'completed'
  })
  const browse = () => run(async () => {
    history.value = await api.listInterviews()
    drawer.value = true
  })
  const load = (id: string) => run(async () => {
    session.value = await api.getInterview(id)
    drawer.value = false
  })
  const remove = (id: string) => run(async () => {
    await api.deleteInterview(id)
    history.value = history.value.filter(s => s.id !== id)
    if (session.value?.id === id) session.value = undefined
  })
  return { session, transcript, last, drawer, history, start, answer, stop, finish, browse, load, remove }
}
