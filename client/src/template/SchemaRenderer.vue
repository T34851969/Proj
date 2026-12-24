<template>
  <div class="sr-page" :class="pageClasses" :style="cssVars">
    <!-- 顶部通栏页眉(banner-header 布局) -->
    <header v-if="schema.layout === 'banner-header'" class="sr-banner">
      <div v-if="showBannerAvatar" class="sr-avatar" :class="`sr-avatar--${schema.header.avatarShape}`">
        <img :src="view.personalInfo.avatar" alt="头像" />
      </div>
      <div class="sr-banner-text">
        <h1 v-if="view.personalInfo.name" class="sr-name">{{ view.personalInfo.name }}</h1>
        <p v-if="view.personalInfo.applicationPosition" class="sr-position">
          求职意向:{{ view.personalInfo.applicationPosition }}
        </p>
        <ul v-if="bannerContacts.length" class="sr-contacts">
          <li v-for="item in bannerContacts" :key="item.key">
            <i :class="item.icon" aria-hidden="true"></i><span>{{ item.text }}</span>
          </li>
        </ul>
      </div>
    </header>

    <div class="sr-body">
      <aside v-if="sideKeys.length" class="sr-sidebar">
        <SchemaSection v-for="key in sideKeys" :key="key" :section-key="key" :resume="view" :schema="schema" area="side" />
      </aside>
      <main class="sr-main">
        <SchemaSection v-for="key in mainKeys" :key="key" :section-key="key" :resume="view" :schema="schema" area="main" />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 通用 Schema 渲染引擎:只凭 schemaConfig 渲染简历,运营在后台上新云端模板无需客户端发版。
 *
 * - 默认读取 useResumeStore(与内置模板一致),也可通过 `data` 传入外部数据(市场缩略图样例)
 * - `preset=false`(简历页/导出):主副色、字号、间距、页边距跟随用户「简历设置」,色阶用 colorShades
 * - `preset=true`(市场/后台预览):全部取 schema 预设值,所见即「应用此模板」后的效果
 * - 分区顺序跟随 sectionOrder;富文本一律经 safeMarked 消毒
 * - 字号用组件内 px 变量,不改写 document 根字号,可同屏渲染多份缩略图
 */
import { computed } from 'vue';
import chroma from 'chroma-js';
import { useResumeStore } from '@/store/useResumeStore';
import { generateColorShades } from '@/utils/colorUtils';
import { FONT_STACKS } from '@/constants/templateMarket';
import type { ColorShades } from '@/types/color';
import type { SectionKey } from '@/types/resume';
import type { TemplateSchema } from '@/types/template';
import SchemaSection from './schema/SchemaSection.vue';
import { toResumeView } from './schema/resumeView';

const props = withDefaults(
  defineProps<{
    schema: TemplateSchema;
    colorShades?: ColorShades;
    preset?: boolean;
    data?: unknown;
  }>(),
  { preset: false, colorShades: undefined, data: undefined }
);

const resumeStore = useResumeStore();
const view = computed(() => toResumeView(props.data ?? resumeStore.$state));
const setting = computed(() => resumeStore.resumeSetting);

const safeColor = (value: string | undefined, fallback: string) =>
  value && chroma.valid(value) ? chroma(value).hex() : fallback;

const primary = computed(() =>
  props.preset ? props.schema.palette.primary : safeColor(setting.value.themeColor1, props.schema.palette.primary)
);
const secondary = computed(() =>
  props.preset ? props.schema.palette.secondary : safeColor(setting.value.themeColor2, props.schema.palette.secondary)
);
const shades = computed<ColorShades>(() =>
  !props.preset && props.colorShades ? props.colorShades : generateColorShades(primary.value)
);

const metrics = computed(() => {
  const s = props.schema;
  if (props.preset) {
    return {
      fontSize: s.typography.fontSize,
      paragraph: s.spacing.paragraph,
      section: s.spacing.section,
      padX: s.spacing.pagePaddingX,
      padY: s.spacing.pagePaddingY,
    };
  }
  const u = setting.value;
  const num = (v: unknown, fallback: number) => (typeof v === 'number' && Number.isFinite(v) ? v : fallback);
  return {
    fontSize: num(u.fontSize, s.typography.fontSize),
    paragraph: num(u.paragraphSpacing, s.spacing.paragraph),
    section: num(u.sectionSpacing, s.spacing.section),
    padX: num(u.padding_left_right, s.spacing.pagePaddingX),
    padY: num(u.padding_top_bottom, s.spacing.pagePaddingY),
  };
});

// 在主色上叠字时选黑/白,保证用户把主色调得很浅时依然可读
const onColor = (bg: string) => (chroma.contrast(bg, '#ffffff') >= 3 ? '#ffffff' : '#1f2937');

const cssVars = computed(() => {
  const p = props.schema.palette;
  const m = metrics.value;
  const tone = props.schema.columns.sidebarTone;
  const filledSide = tone === 'filled';
  const sideBg = filledSide ? primary.value : tone === 'tinted' ? chroma.mix(p.background, primary.value, 0.07, 'rgb').hex() : p.background;
  const sideText = filledSide ? onColor(primary.value) : p.text;
  const sideMuted = filledSide ? chroma(sideText).alpha(0.78).css() : p.muted;
  const sideAccent = filledSide ? (chroma.contrast(secondary.value, primary.value) >= 2 ? secondary.value : sideText) : primary.value;
  return {
    '--sr-primary': primary.value,
    '--sr-secondary': secondary.value,
    '--sr-on-primary': onColor(primary.value),
    '--sr-primary-dark': shades.value.dark,
    '--sr-primary-darker': shades.value.darker,
    '--sr-primary-soft': chroma.mix(p.background, primary.value, 0.1, 'rgb').hex(),
    '--sr-text': p.text,
    '--sr-muted': p.muted,
    '--sr-bg': p.background,
    '--sr-divider': p.divider,
    '--sr-side-bg': sideBg,
    '--sr-side-text': sideText,
    '--sr-side-muted': sideMuted,
    '--sr-side-accent': sideAccent,
    '--sr-side-divider': filledSide ? chroma(sideText).alpha(0.25).css() : p.divider,
    '--sr-side-width': `${props.schema.columns.sidebarWidth}%`,
    '--sr-font': FONT_STACKS[props.schema.typography.fontFamily],
    '--sr-fs': `${m.fontSize}px`,
    '--sr-lh': String(props.schema.typography.lineHeight),
    '--sr-paragraph': `${m.paragraph}px`,
    '--sr-section': `${m.section}px`,
    '--sr-pad-x': `${m.padX}px`,
    '--sr-pad-y': `${m.padY}px`,
  } as Record<string, string>;
});

const order = computed<SectionKey[]>(() => view.value.sectionOrder);
const sidebarSet = computed(() => new Set(props.schema.columns.sidebarSections));

const sideKeys = computed<SectionKey[]>(() => {
  if (props.schema.layout === 'single-column') return [];
  return order.value.filter(
    (k) => sidebarSet.value.has(k) && !(props.schema.layout === 'banner-header' && k === 'personalInfo')
  );
});
const mainKeys = computed<SectionKey[]>(() => {
  const side = new Set(sideKeys.value);
  return order.value.filter(
    (k) => !side.has(k) && !(props.schema.layout === 'banner-header' && k === 'personalInfo')
  );
});

const pageClasses = computed(() => [
  `sr-layout--${props.schema.layout}`,
  `sr-title--${props.schema.sectionTitle.style}`,
  `sr-side--${props.schema.columns.sidebarTone}`,
  {
    'sr-has-side': sideKeys.value.length > 0,
    'sr-side-right': props.schema.columns.sidebarPosition === 'right',
  },
]);

const showBannerAvatar = computed(() => props.schema.header.showAvatar && Boolean(view.value.personalInfo.avatar));
const bannerContacts = computed(() => {
  const p = view.value.personalInfo;
  return [
    { key: 'phone', icon: 'fas fa-phone', text: p.phone },
    { key: 'email', icon: 'fas fa-envelope', text: p.email },
    { key: 'university', icon: 'fas fa-university', text: p.university },
    { key: 'major', icon: 'fas fa-graduation-cap', text: p.major },
    { key: 'politicalStatus', icon: 'fas fa-flag', text: p.politicalStatus },
    { key: 'age', icon: 'fas fa-birthday-cake', text: p.age ? `${p.age}岁` : '' },
    { key: 'gender', icon: 'fas fa-user', text: p.gender },
    { key: 'website', icon: 'fas fa-globe', text: p.website },
  ].filter((r) => r.text && String(r.text).trim());
});
</script>

<style>
/*
 * 非 scoped:同一组件在独立 createApp(PDF 导出)中挂载时也要生效;
 * 全部以 .sr- 前缀隔离,不污染页面其它部分。
 * 颜色全部是 JS 预先算好的具体值(不用 color-mix),html2canvas 可正确解析。
 */
.sr-page {
  width: 794px;
  min-height: 1123px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  background: var(--sr-bg);
  color: var(--sr-text);
  font-family: var(--sr-font);
  font-size: var(--sr-fs);
  line-height: var(--sr-lh);
  text-align: left;
  overflow: hidden;
}

.sr-page *,
.sr-page *::before,
.sr-page *::after {
  box-sizing: border-box;
}

.sr-body {
  flex: 1;
  display: flex;
  align-items: stretch;
}

.sr-side-right .sr-body {
  flex-direction: row-reverse;
}

.sr-main {
  flex: 1;
  min-width: 0;
  padding: var(--sr-pad-y) var(--sr-pad-x);
}

.sr-sidebar {
  flex: 0 0 var(--sr-side-width);
  width: var(--sr-side-width);
  padding: var(--sr-pad-y) calc(var(--sr-pad-x) * 0.6);
  background: var(--sr-side-bg);
  color: var(--sr-side-text);
}

.sr-side--plain .sr-sidebar {
  border-right: 1px solid var(--sr-divider);
}

.sr-side--plain.sr-side-right .sr-sidebar {
  border-right: none;
  border-left: 1px solid var(--sr-divider);
}

.sr-layout--banner-header .sr-sidebar {
  padding-top: var(--sr-pad-y);
}

/* ---------------- 页眉 / 名片 ---------------- */
.sr-profile {
  display: flex;
  align-items: center;
  gap: calc(var(--sr-fs) * 1.2);
  margin-bottom: var(--sr-section);
}

.sr-profile--main.sr-profile--left {
  padding-bottom: var(--sr-section);
  border-bottom: 2px solid var(--sr-primary);
}

.sr-profile--main.sr-profile--left .sr-avatar {
  order: 2;
  margin-left: auto;
}

.sr-profile--center {
  flex-direction: column;
  text-align: center;
}

.sr-profile--main.sr-profile--center {
  padding-bottom: var(--sr-section);
  border-bottom: 1px solid var(--sr-divider);
}

.sr-profile--center .sr-contacts {
  justify-content: center;
}

.sr-profile--main.sr-profile--banner {
  margin: calc(var(--sr-pad-y) * -1) calc(var(--sr-pad-x) * -1) var(--sr-section);
  padding: var(--sr-pad-y) var(--sr-pad-x);
  background: var(--sr-primary);
  color: var(--sr-on-primary);
}

.sr-profile--main.sr-profile--banner .sr-name,
.sr-profile--main.sr-profile--banner .sr-position,
.sr-profile--main.sr-profile--banner .sr-contacts,
.sr-profile--main.sr-profile--banner .sr-contacts i {
  color: var(--sr-on-primary);
}

.sr-profile--side {
  padding-bottom: var(--sr-section);
  border-bottom: 1px solid var(--sr-side-divider);
}

.sr-profile--side .sr-contacts {
  flex-direction: column;
  align-items: flex-start;
  text-align: left;
  gap: calc(var(--sr-paragraph) * 0.5);
  width: 100%;
}

.sr-profile--side .sr-name,
.sr-profile--side .sr-contacts {
  color: var(--sr-side-text);
}

.sr-profile--side .sr-position {
  color: var(--sr-side-accent);
}

.sr-profile--side .sr-contacts i {
  color: var(--sr-side-accent);
}

.sr-profile-main {
  min-width: 0;
  width: 100%;
}

.sr-avatar {
  flex: 0 0 auto;
  width: calc(var(--sr-fs) * 6.4);
  height: calc(var(--sr-fs) * 7.6);
  overflow: hidden;
  border: 2px solid var(--sr-secondary);
  background: var(--sr-primary-soft);
}

.sr-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.sr-avatar--circle {
  height: calc(var(--sr-fs) * 6.4);
  border-radius: 50%;
}

.sr-avatar--rounded {
  border-radius: 10px;
}

.sr-avatar--square {
  border-radius: 0;
}

.sr-name {
  margin: 0;
  font-size: calc(var(--sr-fs) * 2);
  line-height: 1.25;
  font-weight: 700;
  color: var(--sr-primary-darker);
  letter-spacing: 1px;
}

.sr-position {
  margin: calc(var(--sr-paragraph) * 0.5) 0 0;
  font-size: calc(var(--sr-fs) * 1.05);
  color: var(--sr-primary);
  font-weight: 600;
}

.sr-contacts {
  list-style: none;
  margin: var(--sr-paragraph) 0 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: calc(var(--sr-paragraph) * 0.6) calc(var(--sr-fs) * 1.2);
  font-size: calc(var(--sr-fs) * 0.9);
  color: var(--sr-muted);
}

.sr-contacts li {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  word-break: break-all;
}

.sr-contacts i {
  width: 1em;
  text-align: center;
  color: var(--sr-primary);
}

/* 通栏页眉 */
.sr-banner {
  display: flex;
  align-items: center;
  gap: calc(var(--sr-fs) * 1.6);
  padding: calc(var(--sr-pad-y) * 1.1) var(--sr-pad-x);
  background: linear-gradient(120deg, var(--sr-primary) 0%, var(--sr-primary-dark) 100%);
  color: var(--sr-on-primary);
}

.sr-banner .sr-name,
.sr-banner .sr-contacts,
.sr-banner .sr-contacts i {
  color: var(--sr-on-primary);
}

.sr-banner .sr-position {
  color: var(--sr-secondary);
}

.sr-banner .sr-avatar {
  border-color: var(--sr-on-primary);
}

.sr-banner-text {
  min-width: 0;
}

/* ---------------- 分区 ---------------- */
.sr-section {
  margin-bottom: var(--sr-section);
}

.sr-title {
  margin: 0 0 calc(var(--sr-paragraph) + 4px);
  font-size: calc(var(--sr-fs) * 1.2);
  line-height: 1.4;
  font-weight: 700;
  color: var(--sr-primary);
}

.sr-title--bar .sr-title {
  padding-left: 10px;
  border-left: 4px solid var(--sr-primary);
}

.sr-title--underline .sr-title {
  padding-bottom: 4px;
  border-bottom: 2px solid var(--sr-primary);
}

.sr-title--pill .sr-title span {
  display: inline-block;
  padding: 2px 14px;
  border-radius: 999px;
  background: var(--sr-primary);
  color: var(--sr-on-primary);
  font-size: calc(var(--sr-fs) * 1.05);
}

.sr-title--minimal .sr-title {
  font-size: calc(var(--sr-fs) * 1.05);
  letter-spacing: 2px;
  color: var(--sr-text);
  padding-bottom: 4px;
  border-bottom: 1px solid var(--sr-divider);
}

/* 侧栏中的标题随底色调整 */
.sr-sidebar .sr-title {
  color: var(--sr-side-accent);
  font-size: calc(var(--sr-fs) * 1.1);
}

.sr-sidebar .sr-title,
.sr-title--bar .sr-sidebar .sr-title {
  border-color: var(--sr-side-accent);
}

.sr-side--filled.sr-title--pill .sr-sidebar .sr-title span {
  background: var(--sr-side-text);
  color: var(--sr-primary);
}

.sr-side--filled.sr-title--minimal .sr-sidebar .sr-title {
  color: var(--sr-side-text);
  border-color: var(--sr-side-divider);
}

.sr-item {
  margin-bottom: var(--sr-paragraph);
}

.sr-item:last-child {
  margin-bottom: 0;
}

.sr-item-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
}

.sr-item-head strong {
  font-size: calc(var(--sr-fs) * 1.05);
  color: var(--sr-text);
}

.sr-sidebar .sr-item-head {
  flex-direction: column;
  gap: 0;
}

.sr-sidebar .sr-item-head strong,
.sr-sidebar .sr-sub {
  color: var(--sr-side-text);
}

.sr-sub {
  color: var(--sr-primary);
  font-weight: 600;
  font-size: calc(var(--sr-fs) * 0.95);
}

.sr-date {
  flex: 0 0 auto;
  color: var(--sr-muted);
  font-size: calc(var(--sr-fs) * 0.88);
  white-space: nowrap;
}

.sr-sidebar .sr-date {
  color: var(--sr-side-muted);
}

.sr-rich {
  color: var(--sr-text);
}

.sr-sidebar .sr-rich {
  color: var(--sr-side-text);
}

.sr-rich p {
  margin: calc(var(--sr-paragraph) / 2) 0;
}

.sr-rich ul,
.sr-rich ol {
  margin: calc(var(--sr-paragraph) / 2) 0;
  padding-left: 1.3em;
}

.sr-rich strong {
  color: var(--sr-primary-dark);
}

.sr-sidebar .sr-rich strong {
  color: var(--sr-side-accent);
}

.sr-brief {
  margin: calc(var(--sr-paragraph) / 2) 0;
  padding: calc(var(--sr-paragraph) / 2) 10px;
  border-left: 3px solid var(--sr-secondary);
  background: var(--sr-primary-soft);
}

.sr-skills {
  display: flex;
  flex-direction: column;
  gap: calc(var(--sr-paragraph) / 2);
}

.sr-skill p {
  margin: 0;
}

.sr-honor {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  padding: calc(var(--sr-paragraph) / 4) 0;
}

.sr-honor .sr-rich p {
  margin: 0;
}

.sr-sidebar .sr-honor {
  flex-direction: column;
  gap: 0;
}
</style>
