<template>
  <div class="agent-page">
    <div class="workspace">
      <section class="left-panel">
        <div class="panel-header">
          <div>
            <h1>简历智能体</h1>
            <p>以当前简历档案为数据源，配置生成策略后一键生成结构化简历。</p>
          </div>
          <div class="status-box">
            <span class="status-label">后端状态</span>
            <a-tag class="status-tag" :color="backendStatusColor">{{ backendStatusText }}</a-tag>
          </div>
        </div>

        <a-tabs v-model:activeKey="activeTab" class="editor-tabs">
          <a-tab-pane key="strategy" tab="生成策略">
            <div class="form-section">
              <div class="section-title">
                <span>数据来源 · 当前简历档案</span>
                <a-button size="small" @click="goToResumeEditor">去编辑简历</a-button>
              </div>
              <div class="grid-two">
                <div class="source-item">
                  <span>姓名</span>
                  <strong>{{ resumeSource.name || '未填写' }}</strong>
                </div>
                <div class="source-item">
                  <span>应聘岗位</span>
                  <strong>{{ resumeSource.applicationPosition || '未填写' }}</strong>
                </div>
                <div class="source-item">
                  <span>学校</span>
                  <strong>{{ resumeSource.university || '未填写' }}</strong>
                </div>
                <div class="source-item">
                  <span>专业</span>
                  <strong>{{ resumeSource.major || '未填写' }}</strong>
                </div>
              </div>
              <div class="source-counts">
                <a-tag v-for="item in sectionCounts" :key="item.label" class="count-tag">
                  {{ item.label }} {{ item.count }}
                </a-tag>
              </div>
              <p class="source-tip">
                技能、荣誉、自我评价与各段经历直接取自当前简历档案，生成时自动携带，无需重复填写。
              </p>
            </div>

            <div class="form-section">
              <div class="section-title">
                <span>模板与生成策略</span>
              </div>
              <div class="grid-two">
                <a-select
                  v-model:value="agentConfig.templateId"
                  :options="templateOptions"
                  placeholder="选择提示词模板"
                />
                <a-input v-model:value="agentConfig.targetRole" placeholder="目标岗位关键词，如前端开发 / 产品运营" />
              </div>
              <div v-if="selectedTemplate" class="template-card">
                <div class="template-title">
                  <strong>{{ selectedTemplate.name }}</strong>
                  <a-tag class="template-style-tag" color="blue">{{ selectedTemplate.style }}</a-tag>
                </div>
                <p>{{ selectedTemplate.description }}</p>
                <small>适用场景：{{ selectedTemplate.targetAudience }}</small>
              </div>
              <div class="inline-switch">
                <span class="label-with-help">
                  启用知识库检索增强（RAG）
                  <a-tooltip :title="ragHelpText">
                    <question-circle-outlined class="help-icon" />
                  </a-tooltip>
                </span>
                <a-switch v-model:checked="agentConfig.enableRag" />
              </div>
              <div class="inline-switch word-count-row">
                <span>简历正文字数控制</span>
                <div class="word-count-control">
                  <a-slider
                    v-model:value="agentConfig.wordCount"
                    :min="300"
                    :max="2000"
                    :step="50"
                    class="word-count-slider"
                  />
                  <a-input-number
                    :value="agentConfig.wordCount"
                    :min="300"
                    :max="2000"
                    :step="50"
                    :precision="0"
                    size="small"
                    addon-after="字"
                    class="word-count-input"
                    @update:value="handleWordCountInput"
                    @blur="handleWordCountBlur"
                  />
                </div>
              </div>
            </div>

            <div class="form-section">
              <div class="section-title">
                <span>补充生成信息</span>
              </div>
              <div class="grid-two">
                <a-input v-model:value="agentConfig.targetIndustry" placeholder="求职方向 / 行业" />
                <a-input v-model:value="agentConfig.ranking" placeholder="成绩 / 排名，如专业前10%" />
              </div>
              <a-textarea
                v-model:value="agentConfig.courses"
                :auto-size="{ minRows: 2, maxRows: 4 }"
                placeholder="核心课程，使用分号或换行分隔"
                style="margin-top: 12px;"
              />
              <a-textarea
                v-model:value="agentConfig.interests"
                :auto-size="{ minRows: 2, maxRows: 4 }"
                placeholder="兴趣爱好，可选"
                style="margin-top: 12px;"
              />
              <p class="source-tip">补充信息与生成策略会随当前简历档案一起保存，不同岗位档案可各自记忆。</p>
            </div>
          </a-tab-pane>

          <a-tab-pane key="jd-tailor" tab="JD 体检与改写"><JdDiagnosisPanel /></a-tab-pane>
          <a-tab-pane v-if="!isMobile && isAdmin" key="knowledge" tab="知识库管理">
            <KnowledgeBasePanel />
          </a-tab-pane>

          <a-tab-pane v-if="!isMobile && isAdmin" key="model" tab="模型服务">
            <ModelConfigPanel />
          </a-tab-pane>
        </a-tabs>

        <div v-if="activeTab !== 'jd-tailor'" class="action-bar">
          <a-tooltip
            :title="health.status.value === 'down' ? '服务端离线，连接后可用' : '按当前档案数据与生成策略调用智能体'"
          >
            <a-button
              type="primary"
              :loading="generating"
              :disabled="health.status.value === 'down'"
              @click="handleGenerate"
            >
              生成结构化简历
            </a-button>
          </a-tooltip>
        </div>
      </section>

      <GeneratedResultPreview v-if="activeTab !== 'jd-tailor'" :generated-result="generatedResult"
        :template-count="templates.length" :page-loading="pageLoading" :is-admin="isAdmin"
        :last-run-rag-enabled="lastRunRagEnabled" @apply="applyResultToResume" @edit="goToResumeEditor" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { message } from "ant-design-vue";
import { QuestionCircleOutlined } from "@ant-design/icons-vue";
import { useRouter } from "vue-router";
import { generateResume } from '../../api/resume'
import { getPromptTemplates } from '../../api/templates'
import { buildGenerateRequestFromStore } from '../../utils/resumeMapper'
import GeneratedResultPreview from './components/GeneratedResultPreview.vue'
import { useResumeStore } from "../../store";
import { useBackendHealth } from "../../composables/useBackendHealth";
import { useIsMobile } from "../../composables/useIsMobile";
import { useSessionUser } from "../../composables/useSessionUser";
import { sectionLabels } from "../../constants/sectionLabels";
import JdDiagnosisPanel from "./components/JdDiagnosisPanel.vue";
import KnowledgeBasePanel from "./components/KnowledgeBasePanel.vue";
import ModelConfigPanel from "./components/ModelConfigPanel.vue";
import type { GeneratedResumeResponse, PromptTemplate } from "../../types/agent";

const router = useRouter();
const resumeStore = useResumeStore();
const health = useBackendHealth();
// 移动端核心链路版不透出运营类面板(知识库/模型服务)
const { isMobile } = useIsMobile();
// 知识库写操作与模型服务配置仅运营者可见(后端另有 admin 鉴权兜底);随登录/切号即时刷新
const { isAdmin } = useSessionUser();

const activeTab = ref("strategy");
const generating = ref(false);
const pageLoading = ref(false);
const templates = ref<PromptTemplate[]>([]);
const generatedResult = ref<GeneratedResumeResponse | null>(null);
// 记录发起生成时的 RAG 开关,结果区据此区分"未启用"与"启用但未命中"(生成后再拨开关不影响已出结果的说明)
const lastRunRagEnabled = ref(false);

// 管理类 tab 被隐藏(切成普通账号 / 窄屏)时回到生成策略,避免停在不存在的面板上
watch([isAdmin, isMobile], () => {
  if (["knowledge", "model"].includes(activeTab.value) && (isMobile.value || !isAdmin.value)) {
    activeTab.value = "strategy";
  }
});

const ragHelpText = computed(() =>
  `开启后，AI 会先从知识库里挑出与目标岗位最相关的优秀范文、写法规范和岗位 JD 片段作为参考再写简历；生成结果里会列出参考了哪些资料。${
    isAdmin.value ? "资料可在「知识库管理」中维护。" : "知识库由管理员统一维护。"
  }`
);

// 生成策略直接落在简历档案上,随档案保存与切换
const agentConfig = computed(() => resumeStore.agentConfig);

const WORD_COUNT_MIN = 300;
const WORD_COUNT_MAX = 2000;
const WORD_COUNT_DEFAULT = 800;

function handleWordCountInput(val: number | string | null) {
  if (val === null || val === "") return;
  const num = Number(val);
  if (!Number.isFinite(num)) return;
  // 输入过程中在合法范围内即时联动滑块;越界值等失焦或回车时再钳制,避免键入多位数字被中途改写
  if (num >= WORD_COUNT_MIN && num <= WORD_COUNT_MAX) {
    agentConfig.value.wordCount = Math.round(num);
  }
}

function handleWordCountBlur() {
  const num = Number(agentConfig.value.wordCount);
  if (!Number.isFinite(num)) {
    agentConfig.value.wordCount = WORD_COUNT_DEFAULT;
    return;
  }
  agentConfig.value.wordCount = Math.min(WORD_COUNT_MAX, Math.max(WORD_COUNT_MIN, Math.round(num)));
}

const templateOptions = computed(() =>
  templates.value.map((item) => ({
    value: item.id,
    label: item.name
  }))
);

const selectedTemplate = computed(() =>
  templates.value.find((item) => item.id === agentConfig.value.templateId) || null
);

const backendStatusText = computed(() => {
  if (health.status.value === 'down') return "离线";
  if (health.status.value === 'unknown') return "检测中";
  return health.info.value?.provider === "llm-configured" ? "已连接模型接口" : "本地回退模式";
});

const backendStatusColor = computed(() => {
  if (health.status.value === 'down') return "error";
  if (health.status.value === 'unknown') return "default";
  return health.info.value?.provider === "llm-configured" ? "success" : "gold";
});

// 数据来源摘要:全部来自当前简历档案
const resumeSource = computed(() => ({
  name: resumeStore.personalInfo.name,
  applicationPosition: resumeStore.personalInfo.applicationPosition,
  university: resumeStore.personalInfo.university,
  major: resumeStore.personalInfo.major
}));

const sectionCounts = computed(() => [
  { label: sectionLabels.education, count: resumeStore.education.length },
  { label: sectionLabels.projects, count: resumeStore.projects.length },
  { label: sectionLabels.workExperience, count: resumeStore.workExperience.length },
  { label: sectionLabels.skills, count: resumeStore.skills.length },
  { label: sectionLabels.honors, count: resumeStore.honors.length }
]);

// 从当前简历档案 + 生成策略组装请求,不再维护第二份表单
function validateGenerate() {
  const request = buildGenerateRequestFromStore(resumeStore);
  if (!request.name.trim()) {
    message.warning("请先在简历档案中填写姓名");
    return false;
  }
  if (!request.school.trim()) {
    message.warning("请先在简历档案中填写学校");
    return false;
  }
  if (!request.templateId) {
    message.warning("请选择提示词模板");
    return false;
  }
  return true;
}

async function loadInitialData() {
  pageLoading.value = true;
  try {
    templates.value = await getPromptTemplates();
    if (!agentConfig.value.templateId && templates.value.length > 0) {
      agentConfig.value.templateId = templates.value[0].id;
    }
  } catch (error) {
    console.error(error);
    message.error("提示词模板加载失败，请检查服务端连接。");
  } finally {
    pageLoading.value = false;
  }
}

async function handleGenerate() {
  if (health.status.value === 'down') {
    message.warning("服务端离线，请先在账号与设置中配置并启动服务端");
    return;
  }
  if (!validateGenerate()) return;

  generating.value = true;
  try {
    const request = buildGenerateRequestFromStore(resumeStore);
    const result = await generateResume(request);
    lastRunRagEnabled.value = request.enableRag;
    generatedResult.value = result;
    message.success("智能体已生成结构化简历");
  } catch (error) {
    console.error(error);
    message.error("生成失败，请检查后端是否启动或模型接口配置是否正确");
  } finally {
    generating.value = false;
  }
}

function applyResultToResume() {
  if (!generatedResult.value) return;
  resumeStore.applyGeneratedResume(generatedResult.value.resumeData);
  message.success('已将智能生成结果应用到当前简历');
}

function goToResumeEditor() {
  router.push("/");
}

onMounted(() => {
  loadInitialData();
});
</script>

<style scoped>
.agent-page {
  min-height: calc(100vh - 60px);
  padding: 24px;
  background: var(--stage-gradient);
}

.workspace {
  display: grid;
  grid-template-columns: minmax(540px, 1.05fr) minmax(420px, 0.95fr);
  gap: 20px;
  min-height: calc(100vh - 108px);
}

.left-panel {
  border-radius: 22px;
  border: 1px solid var(--border-color);
  background: var(--panel-gradient);
  box-shadow: var(--panel-shadow);
}

.left-panel:only-child { grid-column: 1 / -1; }

.left-panel {
  padding: 22px;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
}

.panel-header h1,
.template-card strong {
  margin: 0;
  color: var(--text-color);
}

.panel-header p,
.template-card p,
.source-tip {
  margin: 6px 0 0;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.6;
}

.panel-header h1 {
  font-size: 24px;
}

.status-box {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  padding: 8px 12px;
  border-radius: 12px;
  background: var(--inset-bg);
  min-width: 120px;
}

.status-label {
  color: var(--text-muted);
  font-size: 12px;
}

.editor-tabs {
  flex: 1;
  min-height: 0;
  margin-top: 16px;
}

.form-section {
  margin-bottom: 20px;
  padding: 18px;
  border-radius: 16px;
  background: var(--inset-bg);
  border: 1px solid var(--border-color);
}

.section-title,
.template-title,
.inline-switch {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.word-count-row {
  margin-top: 12px;
}

.word-count-control {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
  min-width: 0;
}

.word-count-slider {
  flex: 1;
  margin: 0 4px;
}

.word-count-input {
  width: 112px;
  flex-shrink: 0;
}

.section-title {
  margin-bottom: 14px;
  color: var(--text-color);
  font-weight: 600;
}

.grid-two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.source-item {
  padding: 12px 14px;
  border-radius: 12px;
  background: var(--inset-bg-strong);
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.source-item span {
  color: var(--text-muted);
  font-size: 12px;
}

.source-item strong {
  color: var(--text-color);
  font-size: 15px;
}

.source-counts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.count-tag {
  background: var(--inset-bg-strong);
}

.source-tip {
  margin-top: 12px;
}

.template-card {
  margin-top: 12px;
  padding: 14px;
  border-radius: 14px;
  background: var(--inset-bg-strong);
  border: 1px solid var(--border-color);
}

.template-card p {
  margin: 8px 0;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.6;
}

.template-card small {
  color: var(--text-muted);
}

.form-section :deep(.ant-input),
.form-section :deep(.ant-select),
.form-section :deep(.ant-input-affix-wrapper),
.form-section :deep(.ant-input-number),
.form-section :deep(.ant-input-textarea) {
  margin-bottom: 12px;
}

.template-card {
  border-radius: 14px;
  border: 1px solid var(--border-color);
  background: var(--inset-bg-strong);
}

.template-card p {
  white-space: pre-wrap;
  line-height: 1.7;
  color: var(--text-muted);
}

.template-card small {
  color: var(--text-muted);
}

.inline-switch {
  margin-top: 8px;
  color: var(--text-color);
}

.action-bar {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding-top: 10px;
}

.status-tag,
.template-style-tag,
.count-tag {
  border: 1px solid var(--border-color) !important;
  background: var(--inset-bg-strong) !important;
  color: var(--text-color) !important;
}

.label-with-help {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.help-icon {
  color: var(--text-muted);
  cursor: help;
}

.help-icon:hover {
  color: var(--primary-color);
}

@media (max-width: 1380px) {
  .workspace {
    grid-template-columns: 1fr;
  }
}


@media (max-width: 768px) {
  .agent-page {
      min-height: 100svh;
      padding: 12px;
    }

  .workspace {
      display: block;
      min-height: 0;
    }

  .left-panel {
      padding: 14px;
      border-radius: 14px;
    }

  .panel-header,
  .section-title,
  .template-title,
  .inline-switch,
  .action-bar {
      align-items: stretch;
      flex-direction: column;
    }

  .panel-header h1 {
      font-size: 22px;
      line-height: 1.25;
    }

  .status-box {
      min-width: 0;
      text-align: left;
    }

  .form-section {
      padding: 14px;
      border-radius: 12px;
    }

  .grid-two {
      grid-template-columns: 1fr;
    }

  .action-bar :deep(.ant-btn),
  .form-section > :deep(.ant-btn) {
      width: 100%;
    }

  .editor-tabs :deep(.ant-tabs-nav) {
      overflow-x: auto;
    }

  .editor-tabs :deep(.ant-tabs-nav-list) {
      min-width: max-content;
    }
}
</style>
