import type { SectionKey } from './resume';

/** 模板分类(市场筛选维度) */
export type TemplateCategory = 'tech' | 'campus' | 'business' | 'creative';
/** 版式:单栏 / 左右双栏 / 顶部通栏页眉 */
export type TemplateLayout = 'single-column' | 'two-column' | 'banner-header';
/** builtin = 客户端内置 Vue 组件;schema = SchemaRenderer 按配置动态渲染(免发版) */
export type TemplateRenderMode = 'builtin' | 'schema';
export type TemplateStatus = 'published' | 'draft' | 'archived';

export type SectionTitleStyle = 'bar' | 'underline' | 'pill' | 'minimal';
export type HeaderStyle = 'left' | 'center' | 'banner';
export type AvatarShape = 'circle' | 'rounded' | 'square';
export type SidebarTone = 'filled' | 'tinted' | 'plain';
export type FontFamilyPreset = 'sans' | 'serif' | 'rounded' | 'mono';

/** 主副色 + 中性色预设,全部 #RRGGBB */
export interface TemplateSchemaPalette {
  primary: string;
  secondary: string;
  text: string;
  muted: string;
  background: string;
  divider: string;
}

export interface TemplateSchemaHeader {
  style: HeaderStyle;
  showAvatar: boolean;
  avatarShape: AvatarShape;
}

export interface TemplateSchemaColumns {
  /** 侧栏宽度百分比 26..42 */
  sidebarWidth: number;
  sidebarPosition: 'left' | 'right';
  /** 进入侧栏的分区;其余分区按 sectionOrder 进主栏 */
  sidebarSections: SectionKey[];
  sidebarTone: SidebarTone;
}

export interface TemplateSchemaTypography {
  fontFamily: FontFamilyPreset;
  /** 应用模板时写入用户设置的默认字号 12..18 */
  fontSize: number;
  lineHeight: number;
}

export interface TemplateSchemaSpacing {
  paragraph: number;
  section: number;
  pagePaddingX: number;
  pagePaddingY: number;
}

/** 云端模板配置(与后端 TemplateSchemaConfig 一一对应) */
export interface TemplateSchema {
  version: 1;
  layout: TemplateLayout;
  palette: TemplateSchemaPalette;
  header: TemplateSchemaHeader;
  sectionTitle: { style: SectionTitleStyle };
  columns: TemplateSchemaColumns;
  typography: TemplateSchemaTypography;
  spacing: TemplateSchemaSpacing;
}

/** 模板市场条目(与后端 ResumeTemplate 对应;旧格式条目经 normalizeTemplate 补齐) */
export interface Template {
  id: string;
  name: string;
  description: string;
  category: TemplateCategory;
  tags: string[];
  layout: TemplateLayout;
  renderMode: TemplateRenderMode;
  /** 仅 builtin:src/template/<folderPath>/index.vue */
  folderPath: string;
  /** 仅 schema */
  schemaConfig: TemplateSchema | null;
  /** builtin 相对文件名 / http(s) / data:image;空 = 自动渲染微缩预览 */
  thumbnail: string;
  author: string;
  link: string;
  status: TemplateStatus;
  sortOrder: number;
  usageCount: number;
  createdAt?: string;
  updatedAt?: string;
}

/** 运营后台新建/编辑提交体 */
export interface TemplateDraft {
  name: string;
  description: string;
  category: TemplateCategory;
  tags: string[];
  thumbnail: string;
  author: string;
  link: string;
  status: TemplateStatus;
  sortOrder: number;
  schemaConfig: TemplateSchema;
}
