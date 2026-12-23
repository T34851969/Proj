<script setup lang="ts">
import { resumeDataFromStore } from '../../../utils/resumeMapper'
import { computed, ref } from 'vue'
import { message } from 'ant-design-vue'
import { useProfileStore } from '../../../store/useProfileStore'
import { useResumeStore } from '../../../store'
import { useChatPresets } from '../../../composables/useChatPresets'
import { useResumeDiff, applyDiffItemToStore } from '../../../composables/useResumeDiff'
import { diagnoseResume, tailorResume } from '../../../api/ats'
import type { ResumeDiagnoseResponse } from '../../../types/ats'

const store = useResumeStore()
const profiles = useProfileStore()
const { presets } = useChatPresets()
const { edits, reset } = useResumeDiff()
const jd = ref('')
const busy = ref('')
const report = ref<ResumeDiagnoseResponse>()
const note = ref('')
const lastJd = ref('')
const jdChanged = computed(() => jd.value.trim() !== lastJd.value && !!(report.value || edits.value.length || note.value))

async function run(action: 'diagnose' | 'tailor') {
  if (jd.value.trim().length < 20) return message.warning('请至少填写 20 个字符的岗位描述')
  busy.value = action
  const resumeData = resumeDataFromStore(store)
  const payload = { jobDescription: jd.value.trim(), resumeData }
  try {
    if (action === 'diagnose') {
      report.value = await diagnoseResume(payload)
      reset([])
      note.value = ''
    } else {
      const sameJob = payload.jobDescription === lastJd.value
      const missingKeywords = sameJob ? report.value?.keywordSummary.missingKeywords : undefined
      const result = await tailorResume({ ...payload, missingKeywords })
      if (!sameJob) report.value = undefined
      reset(result.diffs)
      note.value = result.meta.fallbackReason ? result.meta.fallbackReason + '，请先填写本地模板再采纳' : ''
      if (!result.diffs.length) note.value = '本次没有需要改写的字段'
    }
    lastJd.value = payload.jobDescription
  } catch (e) { message.error((e as Error).message) }
  finally { busy.value = '' }
}
async function accept(item: typeof edits.value[number]) {
  if (!applyDiffItemToStore(store, item)) return message.warning('请填写模板，或在原文变化后重新改写')
  store.saveToLocalStorage()
  item.state = 'accepted'
  await profiles.flushSave()
  if (profiles.saveState === 'error') message.warning('已写入编辑器，云端同步失败')
  else message.success('已写入编辑器')
}
</script>

<template>
  <div class="diagnosis">
    <aside>
      <h3>目标岗位描述</h3>
      <a-select v-if="presets.length" placeholder="复用面试预设" style="width:100%" :disabled="!!busy"
        :options="presets.map(p => ({ label: p.name, value: p.id }))"
        @change="(id: unknown) => jd = presets.find(p => p.id === id)?.jd || ''" />
      <a-textarea v-model:value="jd" :disabled="!!busy" :rows="12" :maxlength="12000" show-count placeholder="粘贴岗位职责、任职要求等，至少 20 字" />
      <a-space wrap>
        <a-button type="primary" :loading="busy === 'diagnose'" :disabled="!!busy" @click="run('diagnose')">开始体检</a-button>
        <a-button :loading="busy === 'tailor'" :disabled="!!busy" @click="run('tailor')">定向改写</a-button>
      </a-space>
    </aside>
    <section>
      <a-alert v-if="jdChanged" type="info" message="岗位描述已变更，点击重新体检或改写以更新结果" />
      <a-empty v-if="!report && !edits.length && !note" description="输入 JD，查看当前简历的岗位匹配情况" />
      <article v-if="report">
        <a-progress type="circle" :size="88" :percent="report.atsScore" :format="(n?: number) => n + ' 分'" />
        <h3>ATS 体检 · {{ report.meta.provider === 'llm' ? '模型证据对齐' : '规则评分' }}</h3>
        <p>{{ report.meta.fallbackReason }} {{ report.overallAdvice }}</p>
        <p>命中 <a-tag v-for="w in report.keywordSummary.matchedKeywords" :key="w" color="green">{{ w }}</a-tag></p>
        <p>缺失 <a-tag v-for="w in report.keywordSummary.missingKeywords" :key="w" color="red">{{ w }}</a-tag></p>
        <p v-for="r in report.ruleChecks" :key="r.code"><a-tag :color="r.status === 'pass' ? 'green' : 'orange'">{{ r.status }}</a-tag>{{ r.detail }}</p>
        <table><thead><tr><th>岗位要求</th><th>简历原文</th><th>匹配与建议</th></tr></thead>
          <tbody><tr v-for="(row,i) in report.evidenceMappings" :key="i"><td>{{ row.jdRequirement }}</td><td>{{ row.matchedQuote || '—' }}</td><td>{{ row.matchLevel }} {{ row.gapAdvice }}</td></tr></tbody>
        </table>
      </article>
      <a-alert v-if="note" type="info" :message="note" />
      <article v-for="item in edits" :key="item.id">
        <h3>{{ item.label }}</h3><p>{{ item.reason }}</p>
        <a-alert v-if="item.factCheckStatus === 'needs_confirmation'" type="warning" show-icon
          message="疑似新增未证实信息，请核对后再采纳" :description="item.warnings.join('、')" />
        <p class="before">原文　{{ item.before || '空' }}</p>
        <label>建议稿 {{ item.section === 'skills' ? '（每行一项）' : '' }}
          <a-textarea v-model:value="item.after" :disabled="item.state !== 'pending'" auto-size />
        </label>
        <a-space v-if="item.state === 'pending'"><a-button type="primary" @click="accept(item)">采纳此条</a-button>
          <a-button @click="item.state = 'rejected'">忽略</a-button></a-space>
        <a-tag v-else>{{ item.state === 'accepted' ? '已采纳' : '已忽略' }}</a-tag>
      </article>
    </section>
  </div>
</template>

<style scoped>
.diagnosis { display:grid; grid-template-columns: minmax(260px, 1fr) minmax(0, 2fr); gap:24px; color:var(--text-color); }
aside, section, article { display:grid; gap:14px; align-content:start; min-width:0; overflow-wrap:anywhere; }
article { background:var(--inset-bg); padding:20px; border-radius:16px; }
h3,p { margin:0; color:inherit; }
table { width:100%; table-layout:fixed; text-align:left; }
th,td { padding:8px; vertical-align:top; border-bottom:1px solid var(--border-color); }
.before { white-space:pre-wrap; color:var(--text-muted); }
@media(max-width:850px) { .diagnosis { grid-template-columns:minmax(0,1fr); } }
</style>
