<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { parseResumeText, type ParsedResumeText } from '../../../utils/resumeTextParser'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; apply: [value: ParsedResumeText] }>()
const source = ref('')
const parsed = ref<ParsedResumeText>()
const canApply = computed(() => Boolean(parsed.value?.detected.length))
const labels = {
  personalInfo: '个人信息', education: '教育经历', workExperience: '工作/实习',
  projects: '项目经历', skills: '技能', honors: '荣誉奖项', summary: '自我评价',
}
const counts = computed(() => {
  const value = parsed.value
  if (!value) return []
  return [
    ['personalInfo', Object.keys(value.personalInfo).length],
    ['education', value.education.length], ['workExperience', value.workExperience.length],
    ['projects', value.projects.length], ['skills', value.skills.length],
    ['honors', value.honors.length], ['summary', value.summary ? 1 : 0],
  ] as const
})

watch(() => props.open, open => {
  if (!open) return
  source.value = ''
  parsed.value = undefined
})

function analyze() {
  parsed.value = parseResumeText(source.value)
}
function apply() {
  if (!parsed.value || !parsed.value.detected.length) return
  emit('apply', parsed.value)
  emit('close')
}
</script>

<template>
  <a-modal :open="open" title="粘贴文本导入简历" width="760px" ok-text="写入编辑器" cancel-text="取消"
    :ok-button-props="{ disabled: !canApply }" @cancel="emit('close')" @ok="apply">
    <p class="hint">粘贴旧简历文本。支持常见中英文分区标题；解析结果会先预览。只替换已识别到的分区，其他现有内容保留。</p>
    <a-textarea v-model:value="source" :rows="12" :maxlength="30000" show-count
      placeholder="例如：\n个人信息\n姓名：张三 | 邮箱：...\n教育经历\n2022.09-2026.06 某某大学 计算机科学与技术 本科\n项目经历\n校园平台 | 后端开发\n负责……" />
    <div class="actions"><a-button type="primary" ghost :disabled="source.trim().length < 10" @click="analyze">解析并预览</a-button></div>
    <div v-if="parsed" class="preview">
      <h3>识别结果 · {{ parsed.detected.length }}/7 个分区</h3>
      <div class="counts">
        <span v-for="[key, count] in counts" :key="key" :class="{ detected: count > 0 }">
          {{ labels[key] }}：{{ count }}{{ key === 'personalInfo' ? ' 个字段' : key === 'summary' ? ' 段' : ' 条' }}
        </span>
      </div>
      <p v-if="parsed.claimCandidates.length" class="claim-note">识别到 {{ parsed.claimCandidates.length }} 条可能的成果描述（含行动词或量化数据）；这里只标记原文，不会自动补写事实。</p>
      <a-alert v-for="warning in parsed.warnings" :key="warning" type="warning" show-icon :message="warning" />
      <a-alert v-if="canApply" type="info" show-icon message="写入后可在左侧编辑器继续核对和修改。" />
    </div>
  </a-modal>
</template>

<style scoped>
.hint { color: var(--text-muted); margin-bottom: 12px; }
.actions { display: flex; justify-content: flex-end; margin-top: 10px; }
.preview { margin-top: 18px; padding: 14px; border: 1px solid var(--border-color); border-radius: 10px; }
.preview h3 { margin: 0 0 10px; }
.counts { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.counts span { padding: 5px 9px; border-radius: 8px; background: var(--bg-color); color: var(--text-muted); }
.counts span.detected { color: var(--primary-color); border: 1px solid var(--primary-color); }
.claim-note { margin: 0 0 10px; color: var(--text-muted); }
.preview :deep(.ant-alert) { margin-top: 8px; }
</style>
