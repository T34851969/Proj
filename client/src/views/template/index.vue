<script setup lang="ts">
import { ref, onMounted, computed } from 'vue';
import { message } from 'ant-design-vue';
import { ShopOutlined, CheckCircleFilled, EyeOutlined, FireOutlined, CloudOutlined, ReloadOutlined } from '@ant-design/icons-vue';
import { storeToRefs } from 'pinia';
import { getTemplates, reportTemplateUse } from '../../utils/getTemplates';
import { filterTemplates, schemaToResumeSetting, type TemplateFilter } from '../../utils/templateMarket';
import { loadSampleResume } from '../../utils/sampleResume';
import { CATEGORY_LABELS, LAYOUT_LABELS } from '../../constants/templateMarket';
import type { Template, TemplateCategory, TemplateLayout } from '../../types/template';
import type { ResumeSetting } from '../../types/resume';
import { useResumeStore } from '../../store';
import TemplateThumb from '../../components/template/TemplateThumb.vue';
import TemplatePreviewModal from '../../components/template/TemplatePreviewModal.vue';

const templates = ref<Template[]>([]);
const loading = ref(false);
const sample = ref<unknown>(null);
const resumeStore = useResumeStore();
const { resumeSetting } = storeToRefs(resumeStore);

// 筛选条件(本地筛选:与服务端同语义,离线兜底列表同样可用)
const category = ref<TemplateCategory | 'all'>('all');
const layout = ref<TemplateLayout | 'all'>('all');
const keyword = ref('');
const sort = ref<'default' | 'popular'>('default');

const categoryOptions = [
  { label: '全部', value: 'all' },
  ...(Object.keys(CATEGORY_LABELS) as TemplateCategory[]).map((k) => ({ label: CATEGORY_LABELS[k], value: k })),
];
const layoutOptions = [
  { label: '全部布局', value: 'all' },
  ...(Object.keys(LAYOUT_LABELS) as TemplateLayout[]).map((k) => ({ label: LAYOUT_LABELS[k], value: k })),
];

const filter = computed<TemplateFilter>(() => ({
  category: category.value,
  layout: layout.value,
  q: keyword.value,
  sort: sort.value,
}));
const visible = computed(() => filterTemplates(templates.value, filter.value));

const currentTemplate = computed(() => String(resumeSetting.value.currentTemplate || ''));

const load = async () => {
  loading.value = true;
  try {
    templates.value = await getTemplates();
  } catch (error) {
    message.error('获取模板列表失败');
    console.error('获取模板列表失败:', error);
  } finally {
    loading.value = false;
  }
};

onMounted(async () => {
  loadSampleResume().then((data) => (sample.value = data));
  await load();
});

const resetFilters = () => {
  category.value = 'all';
  layout.value = 'all';
  keyword.value = '';
};

// 「用我的简历预览」弹窗
const previewTemplate = ref<Template | null>(null);
const previewOpen = computed({
  get: () => previewTemplate.value !== null,
  set: (v: boolean) => { if (!v) previewTemplate.value = null; },
});

/** 应用模板:切换 currentTemplate;云端模板同步其配色/字号/间距预设;上报使用计数(失败静默) */
const applyTemplate = async (template: Template) => {
  const patch: Partial<ResumeSetting> = { currentTemplate: template.id };
  if (template.renderMode === 'schema' && template.schemaConfig) {
    Object.assign(patch, schemaToResumeSetting(template.schemaConfig));
  }
  resumeStore.updateResumeSetting(patch);
  previewTemplate.value = null;
  message.success(`已应用模板:${template.name}`);

  const count = await reportTemplateUse(template.id);
  if (count !== null) {
    const target = templates.value.find((t) => t.id === template.id);
    if (target) target.usageCount = count;
  }
};
</script>

<template>
  <div class="template-container">
    <div class="page-header">
      <a-typography-title :level="2">
        <shop-outlined />
        模板市场
      </a-typography-title>
      <p class="page-subtitle">内置精品 + 云端动态模板,上新无需更新客户端。选中后可用你自己的简历实时预览。</p>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <a-segmented v-model:value="category" :options="categoryOptions" class="filter-category" />
      <div class="filter-row">
        <a-input-search
          v-model:value="keyword"
          placeholder="搜索模板名称 / 标签"
          allow-clear
          class="filter-search"
        />
        <a-select v-model:value="layout" :options="layoutOptions" class="filter-layout" />
        <a-radio-group v-model:value="sort" button-style="solid" class="filter-sort">
          <a-radio-button value="default">推荐</a-radio-button>
          <a-radio-button value="popular"><fire-outlined /> 热门</a-radio-button>
        </a-radio-group>
        <a-tooltip title="刷新列表">
          <a-button :loading="loading" @click="load"><template #icon><reload-outlined /></template></a-button>
        </a-tooltip>
      </div>
    </div>

    <a-spin :spinning="loading && !templates.length">
      <div v-if="visible.length" class="template-grid">
        <div v-for="template in visible" :key="template.id" class="template-card-wrapper">
          <div
            class="template-card"
            :class="{ 'selected-template': currentTemplate === template.id }"
            @click="previewTemplate = template"
          >
            <div v-if="currentTemplate === template.id" class="selected-badge">
              <check-circle-filled />
            </div>

            <div class="template-image-wrapper">
              <TemplateThumb :template="template" :sample="sample" />
              <span class="badge-mode" :class="template.renderMode">
                <cloud-outlined v-if="template.renderMode === 'schema'" />
                {{ template.renderMode === 'schema' ? '动态云端' : '内置' }}
              </span>
              <span class="badge-layout">{{ LAYOUT_LABELS[template.layout] }}</span>
              <div class="thumb-hover"><eye-outlined /> 用我的简历预览</div>
            </div>

            <div class="template-info">
              <div class="template-title" :title="template.name">{{ template.name }}</div>
              <div class="template-meta">
                <a-tag class="meta-tag" :bordered="false">{{ CATEGORY_LABELS[template.category] }}</a-tag>
                <span class="usage">{{ template.usageCount }} 人使用</span>
              </div>
              <p class="template-description">{{ template.description }}</p>
              <div class="template-tags">
                <span v-for="tag in template.tags.slice(0, 3)" :key="tag" class="tag-chip">#{{ tag }}</span>
              </div>
              <div class="template-author" v-if="template.author">
                作者:<a v-if="template.link" :href="template.link" target="_blank" rel="noopener noreferrer" @click.stop>{{ template.author }}</a>
                <span v-else>{{ template.author }}</span>
              </div>
              <div class="card-actions">
                <a-button size="small" @click.stop="previewTemplate = template">
                  <template #icon><eye-outlined /></template>预览
                </a-button>
                <a-button
                  size="small"
                  :type="currentTemplate === template.id ? 'text' : 'primary'"
                  :class="{ 'selected-button': currentTemplate === template.id }"
                  :disabled="currentTemplate === template.id"
                  @click.stop="applyTemplate(template)"
                >
                  {{ currentTemplate === template.id ? '使用中' : '应用' }}
                </a-button>
              </div>
            </div>
          </div>
        </div>
      </div>
      <a-empty v-else-if="!loading" description="没有符合条件的模板">
        <a-button @click="resetFilters">清空筛选</a-button>
      </a-empty>
    </a-spin>

    <TemplatePreviewModal
      v-model:open="previewOpen"
      :template="previewTemplate"
      :current-id="currentTemplate"
      @apply="applyTemplate"
    />
  </div>
</template>

<style scoped>
.template-container {
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
}

.page-header {
  text-align: center;
  margin-bottom: 18px;
}

.page-header :deep(.ant-typography) {
  margin-bottom: 6px;
}

.page-subtitle {
  margin: 0;
  color: var(--text-muted);
  font-size: 13px;
}

.filter-bar {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px 16px;
  margin: 0 8px 18px;
  border-radius: 16px;
  background: var(--panel-gradient);
  border: 1px solid var(--border-color);
  box-shadow: var(--panel-shadow);
}

.filter-category {
  align-self: flex-start;
  max-width: 100%;
  overflow-x: auto;
}

.filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.filter-search {
  flex: 1 1 220px;
  min-width: 180px;
}

.filter-layout {
  width: 130px;
}

.template-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 20px;
  padding: 8px;
}

.template-card-wrapper {
  position: relative;
}

.template-card {
  position: relative;
  height: 100%;
  padding: 12px;
  border-radius: 18px;
  cursor: pointer;
  transition: transform 0.25s ease, box-shadow 0.25s ease;
  background: var(--panel-gradient);
  border: 1px solid var(--border-color);
  box-shadow: var(--panel-shadow);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.template-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 24px 48px var(--shadow-color);
}

.selected-template {
  border-color: var(--primary-color);
  box-shadow: 0 0 0 1px var(--primary-color), var(--panel-shadow);
}

.selected-badge {
  position: absolute;
  top: -8px;
  right: -8px;
  background: var(--primary-color);
  border-radius: 50%;
  z-index: 2;
  height: 22px;
  width: 22px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.selected-badge :deep(.anticon) {
  color: white;
  font-size: 14px;
}

.template-image-wrapper {
  position: relative;
  border-radius: 8px;
  overflow: hidden;
  box-shadow: 0 6px 18px var(--shadow-color);
}

.badge-mode,
.badge-layout {
  position: absolute;
  top: 8px;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 11px;
  line-height: 18px;
  color: #fff;
  backdrop-filter: blur(4px);
}

.badge-mode {
  left: 8px;
  background: rgba(55, 65, 81, 0.78);
}

.badge-mode.schema {
  background: rgba(37, 99, 235, 0.88);
}

.badge-layout {
  right: 8px;
  background: rgba(17, 24, 39, 0.6);
}

.thumb-hover {
  position: absolute;
  inset: auto 0 0 0;
  padding: 10px;
  text-align: center;
  color: #fff;
  font-size: 13px;
  background: linear-gradient(transparent, rgba(0, 0, 0, 0.6));
  opacity: 0;
  transition: opacity 0.2s ease;
}

.template-card:hover .thumb-hover {
  opacity: 1;
}

.template-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 0 2px;
  flex: 1;
}

.template-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.template-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.meta-tag {
  margin: 0;
  background: var(--inset-bg);
  color: var(--text-color);
}

.usage {
  color: var(--text-muted);
  font-size: 12px;
}

.template-description {
  color: var(--text-muted);
  font-size: 12px;
  line-height: 1.5;
  margin: 2px 0;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 36px;
}

.template-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.tag-chip {
  font-size: 11px;
  color: var(--primary-color);
}

.template-author {
  font-size: 12px;
  color: var(--text-muted);
}

.card-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-top: auto;
  padding-top: 6px;
}

.selected-button {
  background-color: rgba(111, 147, 189, 0.14) !important;
  border: 1px solid rgba(111, 147, 189, 0.5) !important;
  color: var(--primary-color) !important;
}

@media (max-width: 768px) {
  .template-container {
    padding: 16px 12px;
  }

  .page-header {
    text-align: left;
    margin-bottom: 12px;
  }

  .page-header :deep(.ant-typography) {
    font-size: 22px;
  }

  .filter-bar {
    margin: 0 0 14px;
    padding: 10px;
    border-radius: 12px;
  }

  .filter-row {
    gap: 8px;
  }

  .filter-search {
    flex-basis: 100%;
  }

  .filter-layout {
    flex: 1;
  }

  /* 移动端:两列卡片,只保留缩略图/名称/分类,点卡片打开预览弹窗 */
  .template-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
    padding: 0;
  }

  .template-card {
    padding: 6px;
    border-radius: 12px;
    gap: 6px;
  }

  .template-card:hover {
    transform: none;
  }

  .thumb-hover,
  .template-description,
  .template-tags,
  .template-author,
  .card-actions {
    display: none;
  }

  .template-title {
    font-size: 13px;
  }

  .badge-layout {
    display: none;
  }
}
</style>
