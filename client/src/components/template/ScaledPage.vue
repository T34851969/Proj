<template>
  <div ref="frame" class="scaled-page" :class="{ 'scaled-page--clip': clip }" :style="frameStyle">
    <div ref="inner" class="scaled-page__inner" :style="innerStyle">
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 把一张 A4(794px 宽)简历页按容器宽度等比缩放显示。
 * clip=true:固定 A4 比例裁切(缩略图);clip=false:高度随内容(完整预览)。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';

const PAGE_WIDTH = 794;
const PAGE_HEIGHT = 1123;

const props = withDefaults(defineProps<{ clip?: boolean }>(), { clip: false });

const frame = ref<HTMLElement | null>(null);
const inner = ref<HTMLElement | null>(null);
const scale = ref(0.3);
const contentHeight = ref(PAGE_HEIGHT);
let observer: ResizeObserver | null = null;

const measure = () => {
  if (frame.value && frame.value.clientWidth > 0) {
    scale.value = frame.value.clientWidth / PAGE_WIDTH;
  }
  if (inner.value) {
    contentHeight.value = Math.max(PAGE_HEIGHT, inner.value.offsetHeight);
  }
};

onMounted(() => {
  measure();
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(measure);
    if (frame.value) observer.observe(frame.value);
    if (inner.value) observer.observe(inner.value);
  }
});

onBeforeUnmount(() => observer?.disconnect());

const frameStyle = computed(() =>
  props.clip ? {} : { height: `${Math.ceil(contentHeight.value * scale.value)}px` }
);
const innerStyle = computed(() => ({ transform: `scale(${scale.value})` }));
</script>

<style scoped>
.scaled-page {
  position: relative;
  width: 100%;
  overflow: hidden;
  background: #ffffff;
}

.scaled-page--clip {
  padding-top: 141.42%; /* A4 比例 */
}

.scaled-page__inner {
  position: absolute;
  top: 0;
  left: 0;
  width: 794px;
  min-height: 1123px;
  transform-origin: top left;
  background: #ffffff;
  color: #333333;
  pointer-events: none;
}
</style>
