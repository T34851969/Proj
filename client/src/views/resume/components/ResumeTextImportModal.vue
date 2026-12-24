<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { message } from 'ant-design-vue'
import mammoth from 'mammoth/mammoth.browser'
import * as pdfjs from 'pdfjs-dist/legacy/build/pdf.mjs'
import { parseResumeText, type ParsedResumeText, type ResumeSectionKey } from '../../../utils/resumeTextParser'
import type { PersonalInfo } from '../../../types/resume'

pdfjs.GlobalWorkerOptions.workerSrc = new URL('pdfjs-dist/legacy/build/pdf.worker.mjs', import.meta.url).toString()

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; apply: [value: ParsedResumeText] }>()
const source = ref('')
const parsed = ref<ParsedResumeText>()
const fileInput = ref<HTMLInputElement>()
const fileName = ref('')
const busy = ref(false)
const acknowledged = ref(new Set<ResumeSectionKey>())
const selected = ref(new Set<ResumeSectionKey>())
const canApply = computed(() => Boolean(parsed.value?.detected.length)
  && parsed.value!.reviewFlags.every(flag => !selected.value.has(flag.section) || acknowledged.value.has(flag.section))
  && [...selected.value].some(section => parsed.value!.detected.includes(section)))
const labels: Record<ResumeSectionKey, string> = {
  personalInfo: '个人信息', education: '教育经历', workExperience: '工作/实习',
  projects: '项目经历', skills: '技能', honors: '荣誉奖项', summary: '自我评价',
}
const personalLabels: Record<keyof PersonalInfo, string> = {
  name: '姓名', phone: '电话', email: '邮箱', university: '学校', major: '专业', age: '年龄',
  gender: '性别', politicalStatus: '政治面貌', applicationPosition: '求职意向', website: '个人主页', avatar: '头像',
}
const personalFields = computed(() => {
  const info = parsed.value?.personalInfo
  if (!info) return []
  return (Object.keys(info) as Array<keyof PersonalInfo>).map(key => ({ key, label: personalLabels[key], value: info[key] ?? '' }))
})
const counts = computed(() => {
  const value = parsed.value
  if (!value) return []
  return [
    ['personalInfo', Object.keys(value.personalInfo).length], ['education', value.education.length],
    ['workExperience', value.workExperience.length], ['projects', value.projects.length],
    ['skills', value.skills.length], ['honors', value.honors.length], ['summary', value.summary ? 1 : 0],
  ] as const
})
const displaySections = computed(() => counts.value.filter(([key, count]) => count > 0 && parsed.value?.detected.includes(key)))

watch(() => props.open, open => {
  if (!open) return
  source.value = ''
  parsed.value = undefined
  fileName.value = ''
  acknowledged.value = new Set()
  selected.value = new Set()
})

function analyze(text = source.value) {
  source.value = text
  const result = parseResumeText(text)
  parsed.value = result
  selected.value = new Set(result.detected)
  acknowledged.value = new Set()
}

async function extractPdf(file: File) {
  const bytes = new Uint8Array(await file.arrayBuffer())
  const document = await pdfjs.getDocument({ data: bytes }).promise
  const pageLimit = Math.min(document.numPages, 40)
  const pages: string[] = []
  for (let pageNo = 1; pageNo <= pageLimit; pageNo++) {
    const page = await document.getPage(pageNo)
    const content = await page.getTextContent()
    const items = content.items
      .flatMap(item => {
        if (!('str' in item) || !('transform' in item)) return []
        const textItem = item as unknown as { str: string; transform: number[] }
        return [{ text: textItem.str.trim(), x: textItem.transform[4], y: textItem.transform[5] }]
      })
      .filter(item => item.text)
      .sort((a, b) => Math.abs(b.y - a.y) > 3 ? b.y - a.y : a.x - b.x)
    const rows: Array<{ y: number; parts: string[] }> = []
    for (const item of items) {
      const row = rows.find(candidate => Math.abs(candidate.y - item.y) <= 3)
      if (row) row.parts.push(item.text)
      else rows.push({ y: item.y, parts: [item.text] })
    }
    pages.push(rows.map(row => row.parts.join(' ')).join('\n'))
  }
  if (!pages.some(text => text.trim())) throw new Error('PDF 没有可提取的文字；扫描件需要先做 OCR 或复制文字粘贴。')
  return pages.join('\n\n')
}

async function readFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (file.size > 10 * 1024 * 1024) return message.error('文件不能超过 10 MB。')
  busy.value = true
  fileName.value = file.name
  try {
    const extension = file.name.split('.').pop()?.toLocaleLowerCase()
    let text = ''
    if (extension === 'pdf') text = await extractPdf(file)
    else if (extension === 'docx') {
      const result = await mammoth.extractRawText({ arrayBuffer: await file.arrayBuffer() })
      text = result.value
    } else if (extension === 'txt' || extension === 'md') {
      text = await file.text()
    } else throw new Error('请选择 PDF、DOCX、TXT 或 MD 文件。')
    if (!text.trim()) throw new Error('没有从文件中提取到文字。')
    analyze(text)
  } catch (error) {
    fileName.value = ''
    message.error((error as Error).message || '读取文件失败，请改为粘贴文本。')
  } finally {
    busy.value = false
  }
}

function updateList<K extends 'education' | 'workExperience' | 'projects' | 'skills' | 'honors'>(
  key: K, index: number, field: keyof ParsedResumeText[K][number], value: string,
) {
  const item = parsed.value?.[key][index] as Record<string, string> | undefined
  if (item) item[field as string] = value
}
function removeItem(key: 'education' | 'workExperience' | 'projects' | 'skills' | 'honors', index: number) {
  const values = parsed.value?.[key] as unknown[] | undefined
  values?.splice(index, 1)
  if (values?.length === 0) selected.value.delete(key)
}
function mergeWithNext(key: 'education' | 'workExperience' | 'projects' | 'skills' | 'honors', index: number) {
  const values = parsed.value?.[key] as unknown[] | undefined
  const current = values?.[index] as Record<string, string> | undefined
  const next = values?.[index + 1] as Record<string, string> | undefined
  if (!current || !next || !values) return
  for (const [field, value] of Object.entries(next)) {
    if (!value) continue
    if (!current[field]) current[field] = value
    else if (['description', 'briefIntroduction', 'honorName', 'skillName'].includes(field)) {
      const separator = field === 'honorName' || field === 'skillName' ? '、' : '\n'
      if (!current[field].includes(value)) current[field] = `${current[field]}${separator}${value}`
    } else if (!current[field].includes(value)) current[field] = `${current[field]} / ${value}`
  }
  values.splice(index + 1, 1)
}
function toggleSection(key: ResumeSectionKey, checked: boolean) {
  if (checked) selected.value.add(key)
  else selected.value.delete(key)
}
function toggleSelected(key: ResumeSectionKey) { toggleSection(key, !selected.value.has(key)) }
function updatePersonal(key: keyof PersonalInfo, value: string) {
  if (parsed.value) parsed.value.personalInfo[key] = value
}
function toggleAcknowledged(key: ResumeSectionKey) {
  const next = new Set(acknowledged.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  acknowledged.value = next
}
function apply() {
  if (!parsed.value || !canApply.value) return
  parsed.value.detected = parsed.value.detected.filter(section => selected.value.has(section))
  emit('apply', parsed.value)
  emit('close')
}
</script>

<template>
  <a-modal :open="open" title="导入并校对简历" width="820px" ok-text="写入所选分区" cancel-text="取消"
    :ok-button-props="{ disabled: !canApply, loading: busy }" :cancel-button-props="{ disabled: busy }"
    @cancel="emit('close')" @ok="apply">
    <p class="hint">支持粘贴文字或读取 PDF、DOCX、TXT、MD。文件只在浏览器本地提取文字，不会上传。解析后可编辑字段、删除误识别项，并选择要写入的分区。</p>
    <div class="source-actions">
      <a-button :loading="busy" @click="fileInput?.click()">选择文件</a-button>
      <span v-if="fileName" class="filename">{{ fileName }}</span>
      <span class="formats">PDF / DOCX / TXT / MD · 最大 10 MB</span>
      <input ref="fileInput" type="file" accept=".pdf,.docx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain,text/markdown" hidden @change="readFile" />
    </div>
    <a-textarea v-model:value="source" :rows="6" :maxlength="30000" show-count :disabled="busy"
      placeholder="也可以把简历文字粘贴到这里，然后点击“解析 / 重新解析”" />
    <div class="actions"><a-button type="primary" ghost :disabled="source.trim().length < 10 || busy" @click="analyze()">解析 / 重新解析</a-button></div>

    <div v-if="parsed" class="preview">
      <h3>解析校对 · {{ displaySections.length }}/7 个分区</h3>
      <div v-if="displaySections.length" class="counts">
        <label v-for="[key, count] in displaySections" :key="key" class="section-choice">
          <a-checkbox :checked="selected.has(key)" @change="toggleSelected(key)">{{ labels[key] }}（{{ count }}）</a-checkbox>
        </label>
      </div>
      <a-alert v-for="warning in parsed.warnings" :key="warning" type="warning" show-icon :message="warning" />

      <a-alert v-for="flag in parsed.reviewFlags" :key="`${flag.section}:${flag.message}`" type="warning" show-icon>
        <template #message>{{ labels[flag.section] }}需要确认</template>
        <template #description>
          <div>{{ flag.message }}</div>
          <a-checkbox :checked="acknowledged.has(flag.section)" @change="toggleAcknowledged(flag.section)">我已核对该分区的推测字段</a-checkbox>
        </template>
      </a-alert>

      <section v-if="parsed.detected.includes('personalInfo') && selected.has('personalInfo')" class="review-section">
        <h4>个人信息</h4>
        <div class="field-grid">
          <label v-for="field in personalFields" :key="field.key">
            {{ field.label }}
            <a-input :value="field.value" @update:value="updatePersonal(field.key, $event)" />
          </label>
        </div>
      </section>
      <section v-if="parsed.detected.includes('education') && selected.has('education')" class="review-section">
        <h4>教育经历</h4>
        <div v-for="(item, index) in parsed.education" :key="index" class="entry">
          <a-input :value="item.school" placeholder="学校" @update:value="updateList('education', index, 'school', $event)" />
          <a-input :value="item.degree" placeholder="学位" @update:value="updateList('education', index, 'degree', $event)" />
          <a-input :value="item.major" placeholder="专业" @update:value="updateList('education', index, 'major', $event)" />
          <a-input :value="item.startDate" placeholder="开始时间" @update:value="updateList('education', index, 'startDate', $event)" />
          <a-input :value="item.endDate" placeholder="结束时间" @update:value="updateList('education', index, 'endDate', $event)" />
          <div class="row-actions"><a-button type="link" :disabled="index === parsed.education.length - 1" @click="mergeWithNext('education', index)">合并下一条</a-button><a-button danger type="link" @click="removeItem('education', index)">删除</a-button></div>
        </div>
      </section>
      <section v-if="parsed.detected.includes('workExperience') && selected.has('workExperience')" class="review-section">
        <h4>工作 / 实习经历</h4>
        <div v-for="(item, index) in parsed.workExperience" :key="index" class="entry entry-wide">
          <a-input :value="item.company" placeholder="单位" @update:value="updateList('workExperience', index, 'company', $event)" />
          <a-input :value="item.position" placeholder="职位" @update:value="updateList('workExperience', index, 'position', $event)" />
          <a-input :value="item.startDate" placeholder="开始时间" @update:value="updateList('workExperience', index, 'startDate', $event)" />
          <a-input :value="item.endDate" placeholder="结束时间" @update:value="updateList('workExperience', index, 'endDate', $event)" />
          <a-textarea :value="item.description" :rows="2" placeholder="工作内容" @update:value="updateList('workExperience', index, 'description', $event)" />
          <div class="row-actions"><a-button type="link" :disabled="index === parsed.workExperience.length - 1" @click="mergeWithNext('workExperience', index)">合并下一条</a-button><a-button danger type="link" @click="removeItem('workExperience', index)">删除这段</a-button></div>
        </div>
      </section>
      <section v-if="parsed.detected.includes('projects') && selected.has('projects')" class="review-section">
        <h4>项目经历</h4>
        <div v-for="(item, index) in parsed.projects" :key="index" class="entry entry-wide">
          <a-input :value="item.projectName" placeholder="项目名称" @update:value="updateList('projects', index, 'projectName', $event)" />
          <a-input :value="item.role" placeholder="角色" @update:value="updateList('projects', index, 'role', $event)" />
          <a-input :value="item.startDate" placeholder="开始时间" @update:value="updateList('projects', index, 'startDate', $event)" />
          <a-input :value="item.endDate" placeholder="结束时间" @update:value="updateList('projects', index, 'endDate', $event)" />
          <a-input :value="item.briefIntroduction" placeholder="项目简介" @update:value="updateList('projects', index, 'briefIntroduction', $event)" />
          <a-textarea :value="item.description" :rows="2" placeholder="项目描述" @update:value="updateList('projects', index, 'description', $event)" />
          <div class="row-actions"><a-button type="link" :disabled="index === parsed.projects.length - 1" @click="mergeWithNext('projects', index)">合并下一条</a-button><a-button danger type="link" @click="removeItem('projects', index)">删除这段</a-button></div>
        </div>
      </section>
      <section v-if="parsed.detected.includes('skills') && selected.has('skills')" class="review-section">
        <h4>技能</h4>
        <div v-for="(item, index) in parsed.skills" :key="index" class="line-entry">
          <a-input :value="item.skillName" @update:value="updateList('skills', index, 'skillName', $event)" />
          <div class="row-actions"><a-button type="link" :disabled="index === parsed.skills.length - 1" @click="mergeWithNext('skills', index)">合并下一条</a-button><a-button danger type="link" @click="removeItem('skills', index)">删除</a-button></div>
        </div>
      </section>
      <section v-if="parsed.detected.includes('honors') && selected.has('honors')" class="review-section">
        <h4>荣誉奖项</h4>
        <div v-for="(item, index) in parsed.honors" :key="index" class="entry">
          <a-input :value="item.honorName" placeholder="奖项名称" @update:value="updateList('honors', index, 'honorName', $event)" />
          <a-input :value="item.date" placeholder="时间" @update:value="updateList('honors', index, 'date', $event)" />
          <a-input :value="item.description" placeholder="说明" @update:value="updateList('honors', index, 'description', $event)" />
          <div class="row-actions"><a-button type="link" :disabled="index === parsed.honors.length - 1" @click="mergeWithNext('honors', index)">合并下一条</a-button><a-button danger type="link" @click="removeItem('honors', index)">删除</a-button></div>
        </div>
      </section>
      <section v-if="parsed.detected.includes('summary') && selected.has('summary')" class="review-section">
        <h4>自我评价</h4>
        <a-textarea v-model:value="parsed.summary" :rows="3" />
      </section>
      <p v-if="parsed.claimCandidates.length" class="claim-note">识别到 {{ parsed.claimCandidates.length }} 条可能的成果描述；这些是原文摘取，不会自动补造事实。</p>
      <a-alert v-if="canApply" type="info" show-icon message="确认后只替换勾选的分区，未勾选的现有内容保持不变。" />
    </div>
  </a-modal>
</template>

<style scoped>
.hint { color: var(--text-muted); margin-bottom: 12px; }
.source-actions { display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.filename { max-width:220px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; color:var(--text-color); }
.formats { margin-left:auto; color:var(--text-muted); font-size:12px; }
.actions { display:flex; justify-content:flex-end; margin-top:10px; }
.preview { max-height:48vh; overflow:auto; margin-top:16px; padding:14px; border:1px solid var(--border-color); border-radius:10px; }
.preview h3 { margin:0 0 10px; }
.counts { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px; }
.section-choice { padding:5px 9px; border-radius:8px; background:var(--bg-color); }
.preview :deep(.ant-alert) { margin:8px 0; }
.review-section { padding:12px 0; border-top:1px solid var(--border-color); }
.review-section h4 { margin:0 0 8px; }
.field-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:9px; }
.field-grid label { display:grid; gap:4px; color:var(--text-muted); font-size:12px; }
.entry { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)) auto; gap:8px; align-items:start; margin:8px 0; }
.entry-wide { grid-template-columns:repeat(2,minmax(0,1fr)); }
.entry-wide :deep(textarea) { grid-column:1 / -1; }
.line-entry { display:flex; gap:8px; margin:6px 0; }
.row-actions { display:flex; align-items:center; justify-content:flex-end; grid-column:1 / -1; }
.claim-note { margin:10px 0; color:var(--text-muted); }
@media (max-width:600px) { .source-actions { flex-wrap:wrap; }.formats { width:100%; }.field-grid,.entry,.entry-wide { grid-template-columns:1fr 1fr; } }
</style>
