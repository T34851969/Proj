<template>
  <div class="tm-panel">
    <div class="tm-toolbar">
      <div class="tm-summary">
        共 {{ templates.length }} 套 · 已上架 {{ publishedCount }} · 云端 {{ schemaCount }} · 累计使用 {{ totalUsage }}
      </div>
      <a-space>
        <a-button :loading="loading" @click="load">刷新</a-button>
        <a-button type="primary" @click="openCreate">新建云端模板</a-button>
      </a-space>
    </div>

    <a-table
      :data-source="templates"
      :loading="loading"
      :pagination="false"
      row-key="id"
      size="middle"
      :scroll="{ x: 860 }"
    >
      <a-table-column title="预览" :width="72">
        <template #default="{ record }">
          <div class="tm-thumb"><TemplateThumb :template="record" :sample="sample" /></div>
        </template>
      </a-table-column>
      <a-table-column title="模板">
        <template #default="{ record }">
          <div class="tm-name">{{ record.name }}</div>
          <div class="tm-sub">
            <code>{{ record.id }}</code>
            · {{ CATEGORY_LABELS[record.category as TemplateCategory] }}
            · {{ LAYOUT_LABELS[record.layout as TemplateLayout] }}
          </div>
        </template>
      </a-table-column>
      <a-table-column title="类型" :width="96">
        <template #default="{ record }">
          <a-tag :color="record.renderMode === 'schema' ? 'processing' : 'default'">
            {{ record.renderMode === 'schema' ? '动态云端' : '内置' }}
          </a-tag>
        </template>
      </a-table-column>
      <a-table-column title="状态" :width="90">
        <template #default="{ record }">
          <a-tag :color="statusColor(record.status)">{{ STATUS_LABELS[record.status as TemplateStatus] }}</a-tag>
        </template>
      </a-table-column>
      <a-table-column title="排序" :width="100">
        <template #default="{ record }">
          <a-input-number
            :value="record.sortOrder"
            :min="0"
            :max="100000"
            size="small"
            style="width: 80px"
            @change="(v: number | null) => changeSort(record, v)"
          />
        </template>
      </a-table-column>
      <a-table-column title="使用量" data-index="usageCount" :width="80" />
      <a-table-column title="操作" :width="230">
        <template #default="{ record }">
          <a-space :size="4" wrap>
            <a-button size="small" :type="record.status === 'published' ? 'default' : 'primary'" @click="togglePublish(record)">
              {{ record.status === 'published' ? '下架' : '上架' }}
            </a-button>
            <a-button size="small" @click="openEdit(record)">编辑</a-button>
            <a-button v-if="record.status !== 'archived'" size="small" @click="setStatus(record, 'archived')">归档</a-button>
            <a-tooltip v-if="record.renderMode === 'builtin'" title="内置模板随客户端发布,只能下架/归档,不可删除">
              <a-button size="small" danger disabled>删除</a-button>
            </a-tooltip>
            <a-popconfirm
              v-else
              title="删除后已选用该模板的用户将回退显示第一套模板,确定删除?"
              ok-text="删除"
              cancel-text="取消"
              @confirm="remove(record)"
            >
              <a-button size="small" danger>删除</a-button>
            </a-popconfirm>
          </a-space>
        </template>
      </a-table-column>
    </a-table>

    <!-- 新建 / 编辑 -->
    <a-modal
      v-model:open="editorOpen"
      :title="editingId ? `编辑模板:${draft.name}` : '新建云端模板'"
      :width="editorWidth"
      :confirm-loading="saving"
      ok-text="保存"
      cancel-text="取消"
      destroy-on-close
      centered
      @ok="save"
    >
      <div class="tm-editor">
        <a-form layout="vertical" class="tm-form">
          <h4>基本信息</h4>
          <a-form-item label="名称" required>
            <a-input v-model:value="draft.name" :maxlength="40" show-count />
          </a-form-item>
          <a-form-item label="描述">
            <a-textarea v-model:value="draft.description" :maxlength="200" :auto-size="{ minRows: 2, maxRows: 3 }" />
          </a-form-item>
          <div class="tm-grid">
            <a-form-item label="分类">
              <a-select v-model:value="draft.category" :options="categoryOptions" />
            </a-form-item>
            <a-form-item label="排序(小在前)">
              <a-input-number v-model:value="draft.sortOrder" :min="0" :max="100000" style="width: 100%" />
            </a-form-item>
          </div>
          <a-form-item label="标签(回车添加,最多 8 个)">
            <a-select v-model:value="draft.tags" mode="tags" :max-tag-count="8" :token-separators="[',', ',']" />
          </a-form-item>
          <a-form-item label="状态">
            <a-radio-group v-model:value="draft.status" button-style="solid" size="small">
              <a-radio-button v-for="(label, key) in STATUS_LABELS" :key="key" :value="key">{{ label }}</a-radio-button>
            </a-radio-group>
          </a-form-item>
          <div class="tm-grid">
            <a-form-item label="作者">
              <a-input v-model:value="draft.author" :maxlength="40" />
            </a-form-item>
            <a-form-item label="作者链接(http/https)">
              <a-input v-model:value="draft.link" placeholder="可留空" />
            </a-form-item>
          </div>
          <a-form-item label="封面图地址(可留空,留空自动渲染缩略预览)">
            <a-input v-model:value="draft.thumbnail" placeholder="https://… 或 data:image/png;base64,…" :disabled="isBuiltin" />
          </a-form-item>

          <template v-if="!isBuiltin">
            <h4>版式</h4>
            <a-form-item label="布局">
              <a-radio-group v-model:value="schema.layout" button-style="solid" size="small">
                <a-radio-button v-for="(label, key) in LAYOUT_LABELS" :key="key" :value="key">{{ label }}</a-radio-button>
              </a-radio-group>
            </a-form-item>
            <div class="tm-grid">
              <a-form-item label="页眉样式">
                <a-select v-model:value="schema.header.style" :options="headerOptions" :disabled="schema.layout === 'banner-header'" />
              </a-form-item>
              <a-form-item label="分区标题">
                <a-select v-model:value="schema.sectionTitle.style" :options="titleOptions" />
              </a-form-item>
            </div>
            <div class="tm-grid">
              <a-form-item label="显示头像">
                <a-switch v-model:checked="schema.header.showAvatar" />
              </a-form-item>
              <a-form-item label="头像形状">
                <a-select v-model:value="schema.header.avatarShape" :options="avatarOptions" :disabled="!schema.header.showAvatar" />
              </a-form-item>
            </div>

            <template v-if="schema.layout !== 'single-column'">
              <h4>侧栏</h4>
              <a-form-item :label="`侧栏宽度 ${schema.columns.sidebarWidth}%`">
                <a-slider v-model:value="schema.columns.sidebarWidth" :min="26" :max="42" />
              </a-form-item>
              <div class="tm-grid">
                <a-form-item label="位置">
                  <a-radio-group v-model:value="schema.columns.sidebarPosition" size="small">
                    <a-radio-button value="left">左</a-radio-button>
                    <a-radio-button value="right">右</a-radio-button>
                  </a-radio-group>
                </a-form-item>
                <a-form-item label="底色">
                  <a-radio-group v-model:value="schema.columns.sidebarTone" size="small">
                    <a-radio-button value="filled">主色填充</a-radio-button>
                    <a-radio-button value="tinted">浅色</a-radio-button>
                    <a-radio-button value="plain">无</a-radio-button>
                  </a-radio-group>
                </a-form-item>
              </div>
              <a-form-item label="放入侧栏的分区(其余进主栏,顺序跟随用户拖拽)">
                <a-checkbox-group v-model:value="schema.columns.sidebarSections" :options="sidebarOptions" />
              </a-form-item>
            </template>

            <h4>配色</h4>
            <div class="tm-presets">
              <button
                v-for="preset in PALETTE_PRESETS"
                :key="preset.name"
                type="button"
                class="tm-preset"
                :title="preset.name"
                :style="{ background: `linear-gradient(135deg, ${preset.primary} 50%, ${preset.secondary} 50%)` }"
                @click="applyPalette(preset)"
              />
            </div>
            <div class="tm-colors">
              <label v-for="item in colorFields" :key="item.key" class="tm-color">
                <input v-model="schema.palette[item.key]" type="color" />
                <span>{{ item.label }}</span>
              </label>
            </div>

            <h4>字体与间距(应用模板时写入用户设置的默认值)</h4>
            <div class="tm-grid">
              <a-form-item label="字体">
                <a-select v-model:value="schema.typography.fontFamily" :options="fontOptions" />
              </a-form-item>
              <a-form-item :label="`字号 ${schema.typography.fontSize}px`">
                <a-slider v-model:value="schema.typography.fontSize" :min="12" :max="18" />
              </a-form-item>
            </div>
            <a-form-item :label="`行高 ${schema.typography.lineHeight}`">
              <a-slider v-model:value="schema.typography.lineHeight" :min="1.2" :max="2.2" :step="0.05" />
            </a-form-item>
            <div class="tm-grid">
              <a-form-item :label="`段落间距 ${schema.spacing.paragraph}`">
                <a-slider v-model:value="schema.spacing.paragraph" :min="0" :max="30" />
              </a-form-item>
              <a-form-item :label="`区块间距 ${schema.spacing.section}`">
                <a-slider v-model:value="schema.spacing.section" :min="0" :max="30" />
              </a-form-item>
              <a-form-item :label="`左右页边距 ${schema.spacing.pagePaddingX}`">
                <a-slider v-model:value="schema.spacing.pagePaddingX" :min="0" :max="65" />
              </a-form-item>
              <a-form-item :label="`上下页边距 ${schema.spacing.pagePaddingY}`">
                <a-slider v-model:value="schema.spacing.pagePaddingY" :min="0" :max="35" />
              </a-form-item>
            </div>
          </template>
        </a-form>

        <div class="tm-preview">
          <div class="tm-preview-title">实时预览(示例数据)</div>
          <div class="tm-preview-stage">
            <ScaledPage v-if="!isBuiltin">
              <SchemaRenderer :schema="schema" :data="sample ?? undefined" preset />
            </ScaledPage>
            <TemplateThumb v-else-if="editingTemplate" :template="editingTemplate" />
          </div>
        </div>
      </div>
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { message } from 'ant-design-vue';
import {
  createAdminTemplate,
  deleteAdminTemplate,
  fetchAdminTemplates,
  updateAdminTemplate,
} from '@/api/agentAPI';
import type {
  Template,
  TemplateCategory,
  TemplateDraft,
  TemplateLayout,
  TemplateSchema,
  TemplateSchemaPalette,
  TemplateStatus,
} from '@/types/template';
import type { SectionKey } from '@/types/resume';
import {
  CATEGORY_LABELS,
  FONT_LABELS,
  LAYOUT_LABELS,
  SECTION_TITLE_LABELS,
  STATUS_LABELS,
  createDefaultSchema,
} from '@/constants/templateMarket';
import { sectionLabels } from '@/constants/sectionLabels';
import { DEFAULT_SECTION_ORDER } from '@/constants/sectionOrder';
import { normalizeSchema } from '@/utils/templateMarket';
import { loadSampleResume } from '@/utils/sampleResume';
import SchemaRenderer from '@/template/SchemaRenderer.vue';
import ScaledPage from '@/components/template/ScaledPage.vue';
import TemplateThumb from '@/components/template/TemplateThumb.vue';

const templates = ref<Template[]>([]);
const loading = ref(false);
const sample = ref<unknown>(null);

const publishedCount = computed(() => templates.value.filter((t) => t.status === 'published').length);
const schemaCount = computed(() => templates.value.filter((t) => t.renderMode === 'schema').length);
const totalUsage = computed(() => templates.value.reduce((sum, t) => sum + t.usageCount, 0));

const load = async () => {
  loading.value = true;
  try {
    templates.value = await fetchAdminTemplates();
  } catch (error) {
    message.error((error as Error).message || '模板列表加载失败');
  } finally {
    loading.value = false;
  }
};

onMounted(() => {
  load();
  loadSampleResume().then((data) => (sample.value = data));
});

const statusColor = (status: TemplateStatus) =>
  status === 'published' ? 'success' : status === 'draft' ? 'warning' : 'default';

const replaceRow = (updated: Template) => {
  const index = templates.value.findIndex((t) => t.id === updated.id);
  if (index >= 0) templates.value.splice(index, 1, updated);
};

const patch = async (record: Template, body: Parameters<typeof updateAdminTemplate>[1], okText: string) => {
  try {
    replaceRow(await updateAdminTemplate(record.id, body));
    message.success(okText);
  } catch (error) {
    message.error((error as Error).message || '操作失败');
  }
};

const togglePublish = (record: Template) =>
  record.status === 'published'
    ? patch(record, { status: 'draft' }, `已下架:${record.name}`)
    : patch(record, { status: 'published' }, `已上架:${record.name},模板市场刷新即可见`);

const setStatus = (record: Template, status: TemplateStatus) =>
  patch(record, { status }, `${record.name} → ${STATUS_LABELS[status]}`);

let sortTimer: ReturnType<typeof setTimeout> | null = null;
const changeSort = (record: Template, value: number | null) => {
  if (value === null || value === record.sortOrder) return;
  if (sortTimer) clearTimeout(sortTimer);
  sortTimer = setTimeout(async () => {
    await patch(record, { sortOrder: value }, '排序已更新');
    templates.value.sort((a, b) => a.sortOrder - b.sortOrder || a.id.localeCompare(b.id));
  }, 400);
};

const remove = async (record: Template) => {
  try {
    await deleteAdminTemplate(record.id);
    templates.value = templates.value.filter((t) => t.id !== record.id);
    message.success(`已删除:${record.name}`);
  } catch (error) {
    message.error((error as Error).message || '删除失败');
  }
};

// ---------------------------------------------------------------- 编辑器

const editorOpen = ref(false);
const saving = ref(false);
const editingId = ref<string | null>(null);
const editingTemplate = ref<Template | null>(null);
const isBuiltin = computed(() => editingTemplate.value?.renderMode === 'builtin');

const blankDraft = (): TemplateDraft => ({
  name: '',
  description: '',
  category: 'campus',
  tags: [],
  thumbnail: '',
  author: '',
  link: '',
  status: 'draft',
  sortOrder: 100,
  schemaConfig: createDefaultSchema(),
});

const draft = reactive<TemplateDraft>(blankDraft());
const schema = computed<TemplateSchema>(() => draft.schemaConfig);

const openCreate = () => {
  editingId.value = null;
  editingTemplate.value = null;
  Object.assign(draft, blankDraft());
  editorOpen.value = true;
};

const openEdit = (record: Template) => {
  editingId.value = record.id;
  editingTemplate.value = record;
  Object.assign(draft, {
    name: record.name,
    description: record.description,
    category: record.category,
    tags: [...record.tags],
    thumbnail: record.thumbnail,
    author: record.author,
    link: record.link,
    status: record.status,
    sortOrder: record.sortOrder,
    schemaConfig: normalizeSchema(JSON.parse(JSON.stringify(record.schemaConfig ?? {}))),
  });
  editorOpen.value = true;
};

const save = async () => {
  if (!draft.name.trim()) {
    message.warning('请填写模板名称');
    return;
  }
  saving.value = true;
  try {
    const body = JSON.parse(JSON.stringify(draft)) as TemplateDraft;
    if (editingId.value) {
      const { schemaConfig, thumbnail, ...meta } = body;
      const updated = await updateAdminTemplate(
        editingId.value,
        isBuiltin.value ? meta : { ...meta, thumbnail, schemaConfig }
      );
      replaceRow(updated);
      message.success('已保存,模板市场刷新即可见');
    } else {
      const created = await createAdminTemplate(body);
      templates.value = [...templates.value, created].sort((a, b) => a.sortOrder - b.sortOrder);
      message.success(created.status === 'published' ? '已创建并上架,模板市场刷新即可见' : '已创建为草稿');
    }
    editorOpen.value = false;
  } catch (error) {
    message.error((error as Error).message || '保存失败');
  } finally {
    saving.value = false;
  }
};

// ---------------------------------------------------------------- 选项

const categoryOptions = (Object.keys(CATEGORY_LABELS) as TemplateCategory[]).map((k) => ({ value: k, label: CATEGORY_LABELS[k] }));
const headerOptions = [
  { value: 'left', label: '左对齐' },
  { value: 'center', label: '居中' },
  { value: 'banner', label: '主色色块' },
];
const titleOptions = Object.entries(SECTION_TITLE_LABELS).map(([value, label]) => ({ value, label }));
const avatarOptions = [
  { value: 'circle', label: '圆形' },
  { value: 'rounded', label: '圆角' },
  { value: 'square', label: '方形' },
];
const fontOptions = Object.entries(FONT_LABELS).map(([value, label]) => ({ value, label }));
const sidebarOptions = DEFAULT_SECTION_ORDER.map((key: SectionKey) => ({ value: key, label: sectionLabels[key] }));
const colorFields: Array<{ key: keyof TemplateSchemaPalette; label: string }> = [
  { key: 'primary', label: '主色' },
  { key: 'secondary', label: '副色' },
  { key: 'text', label: '正文' },
  { key: 'muted', label: '弱化' },
  { key: 'background', label: '背景' },
  { key: 'divider', label: '分割线' },
];

const PALETTE_PRESETS = [
  { name: '极客蓝', primary: '#2563eb', secondary: '#0ea5e9' },
  { name: '墨绿', primary: '#1f5f4a', secondary: '#c8a456' },
  { name: '暖阳', primary: '#e8590c', secondary: '#fab005' },
  { name: '酒红', primary: '#9d174d', secondary: '#f472b6' },
  { name: '石墨', primary: '#334155', secondary: '#38bdf8' },
  { name: '靛紫', primary: '#5b21b6', secondary: '#a78bfa' },
];
const applyPalette = (preset: { primary: string; secondary: string }) => {
  draft.schemaConfig.palette.primary = preset.primary;
  draft.schemaConfig.palette.secondary = preset.secondary;
};

const editorWidth = computed(() =>
  Math.min(1080, typeof window !== 'undefined' ? window.innerWidth - 24 : 1080)
);
</script>

<style scoped>
.tm-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.tm-summary {
  color: var(--text-muted);
  font-size: 13px;
}

.tm-thumb {
  width: 48px;
  border-radius: 4px;
  overflow: hidden;
  border: 1px solid var(--border-color);
}

.tm-name {
  font-weight: 600;
  color: var(--text-color);
}

.tm-sub {
  font-size: 12px;
  color: var(--text-muted);
}

.tm-editor {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  gap: 20px;
  /* 固定高度 + 子项 min-height:0:表单与预览各自滚动,不撑破弹窗、不压住底部按钮 */
  height: min(68vh, 760px);
}

.tm-form {
  min-height: 0;
  overflow-y: auto;
  padding-right: 8px;
}

.tm-form h4 {
  margin: 14px 0 8px;
  font-size: 13px;
  color: var(--text-color);
  border-left: 3px solid var(--primary-color);
  padding-left: 8px;
}

.tm-form h4:first-child {
  margin-top: 0;
}

.tm-form :deep(.ant-form-item) {
  margin-bottom: 10px;
}

.tm-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 12px;
}

.tm-presets {
  display: flex;
  gap: 8px;
  margin-bottom: 10px;
}

.tm-preset {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 2px solid var(--border-color);
  cursor: pointer;
  padding: 0;
}

.tm-colors {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  margin-bottom: 6px;
}

.tm-color {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-color);
  cursor: pointer;
}

.tm-color input {
  width: 28px;
  height: 28px;
  padding: 0;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
}

.tm-preview {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.tm-preview-title {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 6px;
}

.tm-preview-stage {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  box-shadow: 0 10px 30px var(--shadow-color);
}

@media (max-width: 768px) {
  .tm-editor {
    grid-template-columns: 1fr;
    grid-template-rows: auto;
    height: auto;
  }

  .tm-form {
    overflow: visible;
  }

  .tm-preview {
    order: -1;
  }

  .tm-preview-stage {
    max-height: 40vh;
  }
}
</style>
