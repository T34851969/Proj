<template>
  <div class="template-thumb">
    <img v-if="imageUrl" :src="imageUrl" :alt="template.name" class="template-thumb__img" loading="lazy" />
    <!-- 没有静态封面的云端模板:实时渲染微缩版,不再裂图 -->
    <ScaledPage v-else-if="template.schemaConfig" clip>
      <SchemaRenderer :schema="template.schemaConfig" :data="sample ?? undefined" preset />
    </ScaledPage>
    <div v-else class="template-thumb__empty">暂无预览</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { Template } from '@/types/template';
import SchemaRenderer from '@/template/SchemaRenderer.vue';
import { builtinThumbnailUrl } from '@/template/registry';
import { isExternalThumbnail } from '@/utils/templateMarket';
import ScaledPage from './ScaledPage.vue';

const props = defineProps<{ template: Template; sample?: unknown }>();

const imageUrl = computed(() => {
  const { thumbnail, folderPath, renderMode } = props.template;
  if (!thumbnail) return '';
  if (isExternalThumbnail(thumbnail)) return thumbnail;
  return renderMode === 'builtin' ? builtinThumbnailUrl(folderPath, thumbnail) : '';
});
</script>

<style scoped>
.template-thumb {
  position: relative;
  width: 100%;
  border-radius: 8px;
  overflow: hidden;
  background: #ffffff;
}

.template-thumb__img {
  display: block;
  width: 100%;
  aspect-ratio: 1 / 1.4142;
  object-fit: cover;
  object-position: top;
}

.template-thumb__empty {
  aspect-ratio: 1 / 1.4142;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #9ca3af;
  font-size: 12px;
  background: #f3f4f6;
}
</style>
