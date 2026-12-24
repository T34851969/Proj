<template>
  <a-modal
    :open="open"
    :title="template ? `预览:${template.name}` : '预览'"
    :width="modalWidth"
    :footer="null"
    centered
    destroy-on-close
    wrap-class-name="template-preview-modal"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <template v-if="template">
      <div class="tp-meta">
        <a-tag :color="template.renderMode === 'schema' ? 'processing' : 'default'">
          {{ template.renderMode === 'schema' ? '动态云端' : '内置' }}
        </a-tag>
        <a-tag>{{ CATEGORY_LABELS[template.category] }}</a-tag>
        <a-tag>{{ LAYOUT_LABELS[template.layout] }}</a-tag>
        <span class="tp-usage">{{ template.usageCount }} 人使用</span>
      </div>
      <a-alert
        v-if="resumeEmpty"
        type="info"
        show-icon
        class="tp-alert"
        message="当前简历还是空的,预览只显示版式。可先到「简历制作」页填写或自动填充示例数据。"
      />
      <div class="tp-stage">
        <ScaledPage>
          <component :is="component" v-if="component" v-bind="componentProps" />
        </ScaledPage>
      </div>
      <p v-if="template.renderMode === 'schema'" class="tp-hint">
        应用后将同步该模板的配色、字号与间距,之后仍可在「简历设置」中调整。
      </p>
      <div class="tp-actions">
        <a-button @click="emit('update:open', false)">关闭</a-button>
        <a-button
          type="primary"
          :disabled="isCurrent"
          @click="emit('apply', template)"
        >
          {{ isCurrent ? '当前使用中' : '应用此模板' }}
        </a-button>
      </div>
    </template>
  </a-modal>
</template>

<script setup lang="ts">
/**
 * 「用我的简历预览」:用 useResumeStore 中的真实数据实时渲染所选模板。
 * 云端模板按 schema 预设渲染(即应用后的效果);内置模板沿用用户当前主题色。
 */
import { computed, onBeforeUnmount, watch } from 'vue';
import { storeToRefs } from 'pinia';
import type { Template } from '@/types/template';
import { useResumeStore } from '@/store';
import { generateColorShades } from '@/utils/colorUtils';
import { resolveTemplateComponent, templateExtraProps } from '@/template/registry';
import { CATEGORY_LABELS, LAYOUT_LABELS } from '@/constants/templateMarket';
import ScaledPage from './ScaledPage.vue';

const props = defineProps<{ open: boolean; template: Template | null; currentId: string }>();
const emit = defineEmits<{ (e: 'update:open', v: boolean): void; (e: 'apply', t: Template): void }>();

const resumeStore = useResumeStore();
const { resumeSetting, personalInfo } = storeToRefs(resumeStore);

const component = computed(() => resolveTemplateComponent(props.template));
const componentProps = computed(() => ({
  colorShades: generateColorShades(resumeSetting.value.themeColor1),
  ...templateExtraProps(props.template),
  ...(props.template?.renderMode === 'schema' ? { preset: true } : {}),
}));
const isCurrent = computed(() => props.template?.id === props.currentId);
const resumeEmpty = computed(() => !personalInfo.value?.name);
const modalWidth = computed(() =>
  Math.min(720, typeof window !== 'undefined' ? window.innerWidth - 24 : 720)
);

// 内置模板挂载时会改写根字号(与简历页一致的既有行为),弹窗关闭后还原,避免影响市场页排版
let savedRootFontSize: string | null = null;
watch(
  () => props.open,
  (open) => {
    if (open) {
      savedRootFontSize = document.documentElement.style.fontSize;
    } else if (savedRootFontSize !== null) {
      document.documentElement.style.fontSize = savedRootFontSize;
      savedRootFontSize = null;
    }
  },
  { immediate: true }
);
onBeforeUnmount(() => {
  if (savedRootFontSize !== null) document.documentElement.style.fontSize = savedRootFontSize;
});
</script>

<style scoped>
.tp-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  margin-bottom: 10px;
}

.tp-usage {
  margin-left: auto;
  color: var(--text-muted);
  font-size: 12px;
}

.tp-alert {
  margin-bottom: 10px;
}

.tp-stage {
  max-height: 62vh;
  overflow-y: auto;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  box-shadow: 0 10px 30px var(--shadow-color);
}

.tp-hint {
  margin: 10px 0 0;
  color: var(--text-muted);
  font-size: 12px;
}

.tp-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 12px;
}

@media (max-width: 768px) {
  .tp-stage {
    max-height: 58vh;
  }

  .tp-actions .ant-btn {
    flex: 1;
  }
}
</style>
