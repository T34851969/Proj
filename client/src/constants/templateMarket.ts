import type {
  FontFamilyPreset,
  SectionTitleStyle,
  TemplateCategory,
  TemplateLayout,
  TemplateSchema,
  TemplateStatus,
} from '../types/template';

export const CATEGORY_LABELS: Record<TemplateCategory, string> = {
  tech: '技术研发',
  campus: '校招通用',
  business: '商务正式',
  creative: '创意双栏',
};

export const LAYOUT_LABELS: Record<TemplateLayout, string> = {
  'single-column': '单栏',
  'two-column': '左右双栏',
  'banner-header': '顶部通栏',
};

export const STATUS_LABELS: Record<TemplateStatus, string> = {
  published: '已上架',
  draft: '草稿',
  archived: '已归档',
};

export const SECTION_TITLE_LABELS: Record<SectionTitleStyle, string> = {
  bar: '竖条',
  underline: '下划线',
  pill: '胶囊',
  minimal: '极简',
};

/** 字体族预设:系统字体栈,零字体文件依赖(PDF 导出亦可用) */
export const FONT_STACKS: Record<FontFamilyPreset, string> = {
  sans: '"PingFang SC", "Microsoft YaHei", "Noto Sans SC", "Helvetica Neue", Arial, sans-serif',
  serif: '"Songti SC", "SimSun", "Noto Serif SC", Georgia, "Times New Roman", serif',
  rounded: '"PingFang SC", "Microsoft YaHei UI", "Microsoft YaHei", "Nunito", "Segoe UI", sans-serif',
  mono: '"JetBrains Mono", "Cascadia Code", Consolas, "Microsoft YaHei", monospace',
};

export const FONT_LABELS: Record<FontFamilyPreset, string> = {
  sans: '无衬线',
  serif: '衬线',
  rounded: '圆润',
  mono: '等宽',
};

/** 新建云端模板时的起始配置 */
export const createDefaultSchema = (): TemplateSchema => ({
  version: 1,
  layout: 'single-column',
  palette: {
    primary: '#3b5bdb',
    secondary: '#15aabf',
    text: '#333333',
    muted: '#6b7280',
    background: '#ffffff',
    divider: '#e5e7eb',
  },
  header: { style: 'left', showAvatar: true, avatarShape: 'circle' },
  sectionTitle: { style: 'underline' },
  columns: {
    sidebarWidth: 32,
    sidebarPosition: 'left',
    sidebarSections: ['personalInfo', 'education', 'skills'],
    sidebarTone: 'tinted',
  },
  typography: { fontFamily: 'sans', fontSize: 14, lineHeight: 1.6 },
  spacing: { paragraph: 8, section: 16, pagePaddingX: 36, pagePaddingY: 28 },
});
