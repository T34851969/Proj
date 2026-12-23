import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { expect, it, vi } from 'vitest'
import { diagnoseResume, tailorResume } from '../src/api/ats'
import JdDiagnosisPanel from '../src/views/agent/components/JdDiagnosisPanel.vue'

vi.mock('../src/api/ats', () => ({ diagnoseResume: vi.fn(), tailorResume: vi.fn() }))
vi.mock('../src/composables/useChatPresets', () => ({ useChatPresets: () => ({ presets: [] }) }))
vi.mock('ant-design-vue', () => ({ message: { error: vi.fn() } }))

it('保留编辑中的建议稿，换岗重试成功后更新结果且不沿用旧关键词', async () => {
  vi.mocked(diagnoseResume).mockResolvedValue({
    atsScore: 80, overallAdvice: '原岗位建议', ruleChecks: [], evidenceMappings: [],
    keywordSummary: { matchedKeywords: [], missingKeywords: ['Vue'], coverageRate: 0 },
    meta: { provider: 'llm', latencyMs: 1, fallbackReason: '' },
  })
  vi.mocked(tailorResume).mockResolvedValue({
    diffs: [{ id: '1', section: 'summary', itemId: null, field: 'summary', label: '简介',
      before: '', after: '初稿', reason: '突出经历', factCheckStatus: 'verified', warnings: [] }],
    meta: { provider: 'llm', latencyMs: 1, fallbackReason: '', knowledgeHits: [] },
  })
  const wrapper = mount(JdDiagnosisPanel, { global: {
    plugins: [createPinia()],
    stubs: {
      ATextarea: { props: ['value'], template: `<textarea :value="value" @input="$emit('update:value', $event.target.value)" />` },
      AButton: { template: '<button><slot /></button>' },
      ASpace: { template: '<div><slot /></div>' },
      AAlert: { props: ['message'], template: '<p>{{ message }}</p>' },
      ASelect: true, AEmpty: true, ATag: true, AProgress: true,
    },
  } })
  const jd = '前端工程师负责业务组件开发与日常维护，熟悉 Vue'
  const input = wrapper.get('aside textarea')
  const [diagnose, tailor] = wrapper.findAll('aside button')
  await input.setValue(jd)
  await diagnose!.trigger('click')
  await flushPromises()
  await tailor!.trigger('click')
  await flushPromises()
  expect(vi.mocked(tailorResume).mock.calls[0]![0].missingKeywords).toEqual(['Vue'])
  await wrapper.get('section textarea').setValue('手动编辑')
  await input.setValue(jd + ' ')
  expect(wrapper.text()).not.toContain('岗位描述已变更')
  await input.setValue(jd + ' 和 React')
  expect(wrapper.text()).toContain('岗位描述已变更')
  vi.mocked(tailorResume).mockRejectedValueOnce(new Error('请求失败'))
  await tailor!.trigger('click')
  await flushPromises()
  expect(wrapper.text()).toContain('原岗位建议')
  expect((wrapper.get('section textarea').element as HTMLTextAreaElement).value).toBe('手动编辑')
  await tailor!.trigger('click')
  await flushPromises()
  expect(vi.mocked(tailorResume).mock.calls[2]![0].missingKeywords).toBeUndefined()
  expect(wrapper.text()).not.toContain('原岗位建议')
  expect(wrapper.text()).not.toContain('岗位描述已变更')
  wrapper.unmount()
})
