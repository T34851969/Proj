import type {
  Template,
  TemplateCategory,
  TemplateLayout,
  TemplateSchema,
} from '../types/template';
import type { SectionKey } from '../types/resume';
import { DEFAULT_SECTION_ORDER } from '../constants/sectionOrder';
import { CATEGORY_LABELS, LAYOUT_LABELS, createDefaultSchema } from '../constants/templateMarket';

const HEX = /^#[0-9a-fA-F]{6}$/;
const CATEGORIES = Object.keys(CATEGORY_LABELS) as TemplateCategory[];
const LAYOUTS = Object.keys(LAYOUT_LABELS) as TemplateLayout[];

type Loose = Record<string, unknown>;

const isObj = (v: unknown): v is Loose => typeof v === 'object' && v !== null && !Array.isArray(v);
const pick = <T extends string>(v: unknown, allowed: readonly T[], fallback: T): T =>
  allowed.includes(v as T) ? (v as T) : fallback;
const color = (v: unknown, fallback: string) => (typeof v === 'string' && HEX.test(v) ? v : fallback);
const clamp = (v: unknown, min: number, max: number, fallback: number) => {
  const n = typeof v === 'number' ? v : Number(v);
  return Number.isFinite(n) ? Math.min(max, Math.max(min, n)) : fallback;
};
const str = (v: unknown) => (typeof v === 'string' ? v : v == null ? '' : String(v));

/**
 * 防御式归一化:schema 最终进入内联样式,即便来源是自家服务端/本地缓存,
 * 也只放行白名单枚举、#RRGGBB 颜色与限定范围内的数值。
 */
export function normalizeSchema(raw: unknown): TemplateSchema {
  const d = createDefaultSchema();
  const s = isObj(raw) ? raw : {};
  const palette = isObj(s.palette) ? s.palette : {};
  const header = isObj(s.header) ? s.header : {};
  const title = isObj(s.sectionTitle) ? s.sectionTitle : {};
  const columns = isObj(s.columns) ? s.columns : {};
  const typo = isObj(s.typography) ? s.typography : {};
  const spacing = isObj(s.spacing) ? s.spacing : {};
  const sidebar = Array.isArray(columns.sidebarSections)
    ? (columns.sidebarSections as unknown[]).filter(
        (k, i, arr): k is SectionKey =>
          DEFAULT_SECTION_ORDER.includes(k as SectionKey) && arr.indexOf(k) === i
      )
    : d.columns.sidebarSections;

  return {
    version: 1,
    layout: pick(s.layout, LAYOUTS, d.layout),
    palette: {
      primary: color(palette.primary, d.palette.primary),
      secondary: color(palette.secondary, d.palette.secondary),
      text: color(palette.text, d.palette.text),
      muted: color(palette.muted, d.palette.muted),
      background: color(palette.background, d.palette.background),
      divider: color(palette.divider, d.palette.divider),
    },
    header: {
      style: pick(header.style, ['left', 'center', 'banner'] as const, d.header.style),
      showAvatar: typeof header.showAvatar === 'boolean' ? header.showAvatar : d.header.showAvatar,
      avatarShape: pick(header.avatarShape, ['circle', 'rounded', 'square'] as const, d.header.avatarShape),
    },
    sectionTitle: {
      style: pick(title.style, ['bar', 'underline', 'pill', 'minimal'] as const, d.sectionTitle.style),
    },
    columns: {
      sidebarWidth: Math.round(clamp(columns.sidebarWidth, 26, 42, d.columns.sidebarWidth)),
      sidebarPosition: pick(columns.sidebarPosition, ['left', 'right'] as const, d.columns.sidebarPosition),
      sidebarSections: sidebar,
      sidebarTone: pick(columns.sidebarTone, ['filled', 'tinted', 'plain'] as const, d.columns.sidebarTone),
    },
    typography: {
      fontFamily: pick(typo.fontFamily, ['sans', 'serif', 'rounded', 'mono'] as const, d.typography.fontFamily),
      fontSize: Math.round(clamp(typo.fontSize, 12, 18, d.typography.fontSize)),
      lineHeight: clamp(typo.lineHeight, 1.2, 2.2, d.typography.lineHeight),
    },
    spacing: {
      paragraph: Math.round(clamp(spacing.paragraph, 0, 30, d.spacing.paragraph)),
      section: Math.round(clamp(spacing.section, 0, 30, d.spacing.section)),
      pagePaddingX: Math.round(clamp(spacing.pagePaddingX, 0, 65, d.spacing.pagePaddingX)),
      pagePaddingY: Math.round(clamp(spacing.pagePaddingY, 0, 35, d.spacing.pagePaddingY)),
    },
  };
}

/** 兼容旧格式(仅 id/name/folderPath/...)与新格式条目;无法识别的返回 null */
export function normalizeTemplate(raw: unknown): Template | null {
  if (!isObj(raw) || raw.id == null || raw.id === '') return null;
  const renderMode = raw.renderMode === 'schema' ? 'schema' : 'builtin';
  const folderPath = str(raw.folderPath);
  if (renderMode === 'builtin' && !folderPath) return null;
  const schemaConfig = renderMode === 'schema' ? normalizeSchema(raw.schemaConfig) : null;
  const name = str(raw.name);
  return {
    id: str(raw.id),
    name: name || str(raw.id),
    description: str(raw.description),
    category: pick(raw.category, CATEGORIES, 'campus'),
    tags: Array.isArray(raw.tags) ? raw.tags.map(str).filter(Boolean) : [],
    layout: schemaConfig
      ? schemaConfig.layout
      : pick(raw.layout, LAYOUTS, name.includes('双栏') ? 'two-column' : 'single-column'),
    renderMode,
    folderPath: renderMode === 'builtin' ? folderPath : '',
    schemaConfig,
    thumbnail: str(raw.thumbnail),
    author: str(raw.author),
    link: str(raw.link),
    status: pick(raw.status, ['published', 'draft', 'archived'] as const, 'published'),
    sortOrder: clamp(raw.sortOrder, 0, 100_000, 100),
    usageCount: Math.max(0, Math.floor(clamp(raw.usageCount, 0, Number.MAX_SAFE_INTEGER, 0))),
    createdAt: raw.createdAt ? str(raw.createdAt) : undefined,
    updatedAt: raw.updatedAt ? str(raw.updatedAt) : undefined,
  };
}

export function normalizeTemplateList(raw: unknown): Template[] {
  if (!Array.isArray(raw)) return [];
  const seen = new Set<string>();
  const out: Template[] = [];
  for (const item of raw) {
    const t = normalizeTemplate(item);
    if (t && !seen.has(t.id)) {
      seen.add(t.id);
      out.push(t);
    }
  }
  return out;
}

export interface TemplateFilter {
  category?: TemplateCategory | 'all';
  layout?: TemplateLayout | 'all';
  q?: string;
  sort?: 'default' | 'popular';
}

/** 与服务端 GET /api/templates 同语义的本地筛选(离线兜底列表也能用) */
export function filterTemplates(list: Template[], filter: TemplateFilter = {}): Template[] {
  const q = (filter.q ?? '').trim().toLowerCase();
  const result = list.filter((t) => {
    if (filter.category && filter.category !== 'all' && t.category !== filter.category) return false;
    if (filter.layout && filter.layout !== 'all' && t.layout !== filter.layout) return false;
    if (q) {
      const haystack = [t.name, t.description, t.author, ...t.tags].join(' ').toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    return true;
  });
  const byDefault = (a: Template, b: Template) => a.sortOrder - b.sortOrder || a.id.localeCompare(b.id);
  return result.sort(
    filter.sort === 'popular'
      ? (a, b) => b.usageCount - a.usageCount || byDefault(a, b)
      : byDefault
  );
}

/** 外链缩略图:仅 http(s) 与 data:image,其余(相对文件名)交给内置组件目录解析 */
export const isExternalThumbnail = (thumb: string) =>
  /^https?:\/\//i.test(thumb) || /^data:image\/(png|jpeg|webp|gif);base64,/i.test(thumb);

/** 应用云端模板时写入用户简历设置的预设(主副色/字号/间距/页边距) */
export function schemaToResumeSetting(schema: TemplateSchema) {
  return {
    themeColor1: schema.palette.primary,
    themeColor2: schema.palette.secondary,
    fontSize: schema.typography.fontSize,
    paragraphSpacing: schema.spacing.paragraph,
    sectionSpacing: schema.spacing.section,
    padding_left_right: schema.spacing.pagePaddingX,
    padding_top_bottom: schema.spacing.pagePaddingY,
  };
}
