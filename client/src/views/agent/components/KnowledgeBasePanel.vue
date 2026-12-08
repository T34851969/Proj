<template>
  <a-spin :spinning="loading">
    <a-alert type="info" show-icon class="kb-intro">
      <template #message>知识库 = 给 AI 准备的参考资料库</template>
      <template #description>
        <p class="kb-intro-text">
          把优秀简历范文、STAR 写法规范、岗位 JD 等资料放进来，用户在「生成策略」里打开
          <strong>启用知识库检索增强（RAG）</strong>后，AI 会自动挑出最相关的片段作为参考来写简历。
          检索参数默认已优化，一般无需修改。
        </p>
        <ol class="kb-steps">
          <li>上传文件或手动录入资料</li>
          <li>生成简历时打开 RAG 开关</li>
          <li>在生成结果里查看本次参考了哪些片段</li>
        </ol>
        <p class="kb-intro-note">知识库全站共享：这里的资料会被所有用户的生成参考，请勿放入个人隐私信息。</p>
      </template>
    </a-alert>

    <div class="form-section">
      <div class="section-title">
        <span>添加参考资料</span>
      </div>
      <a-tabs size="small">
        <a-tab-pane key="upload" tab="上传文件">
          <a-upload-dragger
            :showUploadList="false"
            :beforeUpload="handleFileUpload"
            :disabled="uploading"
            accept=".docx,.pdf,.txt,.md"
          >
            <p class="ant-upload-drag-icon">
              <loading-outlined v-if="uploading" />
              <upload-outlined v-else />
            </p>
            <p class="ant-upload-text">{{ uploading ? '正在解析入库…' : '点击或拖拽文件到此区域上传' }}</p>
            <p class="ant-upload-hint">支持 .docx、.pdf、.txt、.md，单文件不超过 20MB；上传后自动切分入库</p>
          </a-upload-dragger>
        </a-tab-pane>
        <a-tab-pane key="text" tab="手动录入">
          <div class="grid-two">
            <a-input v-model:value="documentForm.name" placeholder="资料名称，如「Java 后端优秀简历范文」" :maxlength="200" />
            <a-auto-complete
              v-model:value="documentForm.category"
              :options="categoryOptions"
              placeholder="分类（可选），如岗位 JD / 写作规范"
              :maxlength="100"
            />
          </div>
          <a-textarea
            v-model:value="documentForm.content"
            :auto-size="{ minRows: 5, maxRows: 8 }"
            placeholder="粘贴优秀简历范文、STAR 写法规范、目标岗位 JD 等文本内容"
          />
          <a-button type="primary" :loading="savingDocument" @click="submitDocument">
            保存到知识库
          </a-button>
        </a-tab-pane>
      </a-tabs>
    </div>

    <div class="form-section">
      <div class="section-title">
        <span>已有资料<span v-if="documents.length" class="count-hint">（{{ documents.length }} 份）</span></span>
        <a-button size="small" :loading="loading" @click="loadResources">刷新</a-button>
      </div>
      <a-empty v-if="documents.length === 0" description="知识库还是空的，先上传一份范文或岗位 JD 试试" />
      <div v-else class="knowledge-list">
        <div v-for="item in documents" :key="item.id" class="knowledge-card">
          <div class="knowledge-top">
            <div class="knowledge-head">
              <strong>{{ item.name }}</strong>
              <div class="knowledge-meta">
                <a-tag class="knowledge-category-tag">{{ item.category || '未分类' }}</a-tag>
                <span>{{ item.content.length }} 字</span>
                <span v-if="item.createdAt">{{ formatDate(item.createdAt) }}</span>
              </div>
            </div>
            <a-popconfirm
              title="确定删除这份资料吗？删除后生成时将不再参考它。"
              ok-text="删除"
              cancel-text="取消"
              @confirm="removeDocument(item.id)"
            >
              <a-button size="small" danger ghost>删除</a-button>
            </a-popconfirm>
          </div>
          <p class="knowledge-content" :class="{ collapsed: !expandedIds.has(item.id) }">{{ item.content }}</p>
          <a-button
            v-if="item.content.length > PREVIEW_CHARS"
            type="link"
            size="small"
            class="expand-btn"
            @click="toggleExpanded(item.id)"
          >
            {{ expandedIds.has(item.id) ? '收起' : '展开全文' }}
          </a-button>
        </div>
      </div>
    </div>

    <a-collapse v-model:activeKey="advancedOpen" class="advanced-collapse" ghost>
      <a-collapse-panel key="advanced">
        <template #header>
          <span class="advanced-title">高级检索参数（默认已优化，一般无需修改）</span>
          <a-tag v-if="isCustomized" class="customized-tag" color="orange">已自定义</a-tag>
        </template>
        <div class="config-grid">
          <div class="config-item">
            <label class="config-label">
              分块大小
              <a-tooltip :title="TIPS.chunkSize">
                <question-circle-outlined class="help-icon" />
              </a-tooltip>
            </label>
            <a-input-number
              v-model:value="configForm.chunkSize"
              :min="50"
              :max="2000"
              :step="50"
              :precision="0"
              addon-after="字"
              style="width: 100%;"
            />
          </div>
          <div class="config-item">
            <label class="config-label">
              分块重叠
              <a-tooltip :title="TIPS.chunkOverlap">
                <question-circle-outlined class="help-icon" />
              </a-tooltip>
            </label>
            <a-input-number
              v-model:value="configForm.chunkOverlap"
              :min="0"
              :max="overlapMax"
              :step="10"
              :precision="0"
              addon-after="字"
              style="width: 100%;"
            />
            <small v-if="overlapInvalid" class="config-error">重叠字数必须小于分块大小</small>
          </div>
          <div class="config-item">
            <label class="config-label">
              参考条数（Top K）
              <a-tooltip :title="TIPS.topK">
                <question-circle-outlined class="help-icon" />
              </a-tooltip>
            </label>
            <a-input-number
              v-model:value="configForm.retrievalTopK"
              :min="1"
              :max="100"
              :precision="0"
              addon-after="条"
              style="width: 100%;"
            />
          </div>
          <div class="config-item">
            <label class="config-label">
              匹配算法
              <a-tooltip :title="TIPS.matchAlgorithm">
                <question-circle-outlined class="help-icon" />
              </a-tooltip>
            </label>
            <a-select v-model:value="configForm.matchAlgorithm" :options="MATCH_ALGORITHM_OPTIONS" style="width: 100%;" />
            <small v-if="vectorHint" class="config-hint">{{ vectorHint }}</small>
          </div>
          <div class="config-item">
            <label class="config-label">
              检索实现
              <a-tooltip :title="TIPS.embeddingProvider">
                <question-circle-outlined class="help-icon" />
              </a-tooltip>
            </label>
            <a-select v-model:value="configForm.embeddingProvider" :options="EMBEDDING_PROVIDER_OPTIONS" style="width: 100%;" />
          </div>
        </div>
        <div class="advanced-actions">
          <a-button size="small" :disabled="isRecommended" @click="resetToRecommended">恢复推荐默认值</a-button>
          <a-button
            size="small"
            type="primary"
            :loading="savingConfig"
            :disabled="!isDirty || overlapInvalid"
            @click="saveConfig"
          >
            保存配置
          </a-button>
        </div>
        <p class="advanced-note">修改分块大小或重叠后，已有资料会在下次检索时按新参数重新切分。</p>
      </a-collapse-panel>
    </a-collapse>
  </a-spin>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { message } from "ant-design-vue";
import { LoadingOutlined, QuestionCircleOutlined, UploadOutlined } from "@ant-design/icons-vue";
import {
  createKnowledgeDocument,
  deleteKnowledgeDocument,
  getKnowledgeBaseConfig,
  getKnowledgeDocuments,
  updateKnowledgeBaseConfig,
  uploadKnowledgeDocument,
  type ApiError,
} from "../../../api/agentAPI";
import { useBackendHealth } from "../../../composables/useBackendHealth";
import type {
  KnowledgeBaseConfig,
  KnowledgeDocument,
} from "../../../types/agent";

const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;
const ALLOWED_EXTENSIONS = [".docx", ".pdf", ".txt", ".md"];
const PREVIEW_CHARS = 120;

// 与后端 knowledge_base.DEFAULT_CONFIG 保持一致
const RECOMMENDED_CONFIG: KnowledgeBaseConfig = {
  chunkSize: 300,
  chunkOverlap: 50,
  retrievalTopK: 5,
  matchAlgorithm: "token-overlap",
  embeddingProvider: "local",
};

// value 与后端 Literal 保持一致,仅展示文案中文化
const MATCH_ALGORITHM_OPTIONS = [
  { value: "token-overlap", label: "关键词快速匹配（推荐，无需额外模型）" },
  { value: "vector-cosine", label: "AI 语义向量匹配（更精准，需服务端安装向量模型）" },
];
const EMBEDDING_PROVIDER_OPTIONS = [
  { value: "local", label: "本地服务器检索（隐私安全，零外部依赖）" },
];

const TIPS = {
  chunkSize: "把长文档切成多少字一张的「资料卡片」。太小容易断章取义，太大会混进无关内容。推荐 300 字。",
  chunkOverlap: "相邻两张卡片首尾重叠的字数，防止一句话被拦腰截断。必须小于分块大小，推荐 50 字。",
  topK: "每次生成简历时，挑选最相关的前几张卡片交给 AI 参考。太少参考不足，太多会稀释重点。推荐 5 条。",
  matchAlgorithm:
    "关键词匹配：按字面相同的词找资料，速度快、无需额外模型；语义匹配：理解意思找资料（如「后端」也能匹配「服务端开发」），更精准但需服务端装好向量模型，未就绪时会自动退回关键词匹配。",
  embeddingProvider: "检索全程在你自己的服务器上完成，资料不会发送给第三方。",
};

const CATEGORY_SUGGESTIONS = ["优秀简历范文", "STAR 写法规范", "岗位 JD", "行业经验"];

const health = useBackendHealth();

const loading = ref(false);
const config = ref<KnowledgeBaseConfig | null>(null);
const documents = ref<KnowledgeDocument[]>([]);
const savingConfig = ref(false);
const advancedOpen = ref<string[]>([]);
const configForm = reactive<KnowledgeBaseConfig>({ ...RECOMMENDED_CONFIG });

const documentForm = reactive({ name: "", category: "", content: "" });
const savingDocument = ref(false);
const uploading = ref(false);
const expandedIds = ref(new Set<string>());

const categoryOptions = computed(() => {
  const existing = documents.value.map((item) => item.category).filter(Boolean);
  const merged = Array.from(new Set([...CATEGORY_SUGGESTIONS, ...existing]));
  const keyword = documentForm.category.trim();
  return merged
    .filter((item) => !keyword || item.includes(keyword))
    .map((value) => ({ value }));
});

const CONFIG_KEYS = Object.keys(RECOMMENDED_CONFIG) as Array<keyof KnowledgeBaseConfig>;

function sameConfig(a: KnowledgeBaseConfig, b: KnowledgeBaseConfig) {
  return CONFIG_KEYS.every((key) => a[key] === b[key]);
}

const isDirty = computed(() => !config.value || !sameConfig(configForm, config.value));
const isRecommended = computed(() => sameConfig(configForm, RECOMMENDED_CONFIG));
const isCustomized = computed(() => Boolean(config.value && !sameConfig(config.value, RECOMMENDED_CONFIG)));
const overlapMax = computed(() => Math.max(0, Math.min(500, (configForm.chunkSize || 50) - 1)));
const overlapInvalid = computed(() => configForm.chunkOverlap >= configForm.chunkSize);

const vectorHint = computed(() => {
  if (configForm.matchAlgorithm !== "vector-cosine") return "";
  const state = health.info.value?.embedding || "";
  if (state === "ready") return "服务端向量模型已就绪。";
  if (state === "loading") return "服务端向量模型加载中，就绪前会暂时使用关键词匹配。";
  return "服务端暂未安装/加载向量模型，检索时会自动退回关键词匹配。";
});

function fillForm(source: KnowledgeBaseConfig) {
  CONFIG_KEYS.forEach((key) => {
    (configForm as Record<string, unknown>)[key] = source[key];
  });
}

async function loadResources() {
  loading.value = true;
  try {
    const [loadedConfig, loadedDocuments] = await Promise.all([
      getKnowledgeBaseConfig(),
      getKnowledgeDocuments(),
    ]);
    config.value = loadedConfig;
    documents.value = loadedDocuments;
    if (loadedConfig) fillForm(loadedConfig);
  } catch (error) {
    console.error(error);
    message.error((error as ApiError).message || "知识库加载失败，请检查服务端连接");
  } finally {
    loading.value = false;
  }
}

function resetToRecommended() {
  fillForm(RECOMMENDED_CONFIG);
  message.info("已填入推荐默认值，点击「保存配置」后生效");
}

async function saveConfig() {
  if (overlapInvalid.value) {
    message.warning("分块重叠必须小于分块大小");
    return;
  }
  savingConfig.value = true;
  try {
    const updated = await updateKnowledgeBaseConfig({ ...configForm });
    config.value = updated;
    fillForm(updated);
    message.success("检索参数已保存");
  } catch (error) {
    console.error(error);
    message.error((error as ApiError).message || "保存检索参数失败");
  } finally {
    savingConfig.value = false;
  }
}

async function submitDocument() {
  if (!documentForm.name.trim() || !documentForm.content.trim()) {
    message.warning("请先填写资料名称和内容");
    return;
  }
  savingDocument.value = true;
  try {
    await createKnowledgeDocument({
      name: documentForm.name.trim(),
      category: documentForm.category.trim() || "未分类",
      content: documentForm.content,
    });
    documentForm.name = "";
    documentForm.category = "";
    documentForm.content = "";
    await loadResources();
    message.success("资料已存入知识库");
  } catch (error) {
    console.error(error);
    message.error((error as ApiError).message || "保存资料失败");
  } finally {
    savingDocument.value = false;
  }
}

async function removeDocument(documentId: string) {
  try {
    await deleteKnowledgeDocument(documentId);
    documents.value = documents.value.filter((item) => item.id !== documentId);
    message.success("资料已删除");
  } catch (error) {
    console.error(error);
    message.error((error as ApiError).message || "删除资料失败");
  }
}

function toggleExpanded(id: string) {
  const next = new Set(expandedIds.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  expandedIds.value = next;
}

function formatDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

async function handleFileUpload(file: File) {
  const ext = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    message.error("仅支持 .docx、.pdf、.txt、.md 格式");
    return false;
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    message.error("文件大小不能超过 20MB");
    return false;
  }
  uploading.value = true;
  try {
    await uploadKnowledgeDocument(file);
    await loadResources();
    message.success(`文件「${file.name}」已解析并入库`);
  } catch (error) {
    console.error(error);
    message.error((error as ApiError).message || "文件上传失败");
  } finally {
    uploading.value = false;
  }
  return false;
}

onMounted(loadResources);

defineExpose({ refresh: loadResources });
</script>

<style scoped>
.kb-intro {
  margin-bottom: 20px;
  border-radius: 16px;
}

.kb-intro-text,
.kb-intro-note {
  margin: 0;
  line-height: 1.7;
}

.kb-intro-note {
  margin-top: 6px;
  color: var(--text-muted);
  font-size: 12px;
}

.kb-steps {
  margin: 8px 0 0;
  padding-left: 20px;
  line-height: 1.8;
}

.form-section {
  margin-bottom: 20px;
  padding: 18px;
  border-radius: 16px;
  background: var(--inset-bg);
  border: 1px solid var(--border-color);
}

.section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
  color: var(--text-color);
  font-weight: 600;
}

.count-hint {
  color: var(--text-muted);
  font-weight: 400;
  font-size: 13px;
}

.grid-two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.form-section :deep(.ant-input),
.form-section :deep(.ant-select),
.form-section :deep(.ant-input-affix-wrapper),
.form-section :deep(.ant-input-number),
.form-section :deep(.ant-input-textarea) {
  margin-bottom: 12px;
}

.knowledge-card {
  padding: 16px;
  border-radius: 14px;
  border: 1px solid var(--border-color);
  background: var(--inset-bg-strong);
}

.knowledge-card + .knowledge-card {
  margin-top: 14px;
}

.knowledge-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.knowledge-head {
  min-width: 0;
}

.knowledge-head strong {
  color: var(--text-color);
  word-break: break-all;
}

.knowledge-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  color: var(--text-muted);
  font-size: 12px;
}

.knowledge-category-tag {
  margin: 0;
  border: 1px solid var(--border-color) !important;
  background: var(--inset-bg) !important;
  color: var(--text-color) !important;
}

.knowledge-content {
  margin: 10px 0 0;
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.7;
  color: var(--text-muted);
}

.knowledge-content.collapsed {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  overflow: hidden;
}

.expand-btn {
  padding: 0;
  margin-top: 4px;
}

.advanced-collapse {
  border-radius: 16px;
  background: var(--inset-bg);
  border: 1px solid var(--border-color);
}

.advanced-collapse :deep(.ant-collapse-header) {
  align-items: center !important;
  color: var(--text-color) !important;
}

.advanced-title {
  font-weight: 600;
}

.customized-tag {
  margin-left: 8px;
}

.config-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.config-item {
  padding: 14px;
  border-radius: 14px;
  background: var(--inset-bg-strong);
  border: 1px solid var(--border-color);
}

.config-label {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
  color: var(--text-muted);
  font-size: 12px;
}

.help-icon {
  color: var(--text-muted);
  cursor: help;
}

.help-icon:hover {
  color: var(--primary-color);
}

.config-hint,
.config-error {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.5;
}

.config-hint {
  color: var(--text-muted);
}

.config-error {
  color: var(--ant-color-error, #ff4d4f);
}

.advanced-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 14px;
}

.advanced-note {
  margin: 8px 0 0;
  color: var(--text-muted);
  font-size: 12px;
  text-align: right;
}

@media (max-width: 768px) {
  .grid-two,
  .config-grid {
    grid-template-columns: 1fr;
  }
}
</style>
