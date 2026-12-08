import { defineAsyncComponent, markRaw, type Component } from 'vue';
import type { Template } from '../types/template';
import SchemaRenderer from './SchemaRenderer.vue';

/**
 * 模板组件注册表:内置模板(随客户端发布的 Vue 组件)与云端 schema 模板
 * 统一在这里解析为「组件 + props」,预览、市场弹窗与 PDF 导出共用,避免三处各写一套。
 */
const builtinModules = import.meta.glob('./*/index.vue');
const builtinImages = import.meta.glob('./*/*.{jpg,jpeg,png,webp}', {
  eager: true,
  query: '?url',
  import: 'default',
}) as Record<string, string>;

const moduleKey = (folderPath: string) => `./${folderPath}/index.vue`;

export const isBuiltinAvailable = (folderPath: string) =>
  Boolean(folderPath) && moduleKey(folderPath) in builtinModules;

/** 内置模板目录下的封面图 URL;不存在时返回空串 */
export const builtinThumbnailUrl = (folderPath: string, file: string) =>
  (folderPath && file && builtinImages[`./${folderPath}/${file}`]) || '';

/** 加载组件定义本身(PDF 导出用 createApp 挂载时需要) */
export async function loadTemplateComponent(template: Template): Promise<Component | null> {
  if (template.renderMode === 'schema') return SchemaRenderer;
  const loader = builtinModules[moduleKey(template.folderPath)];
  if (!loader) return null;
  const mod = (await loader()) as { default: Component };
  return mod.default;
}

/** 响应式渲染用:返回可直接给 <component :is> 的组件(内置模板为异步组件) */
export function resolveTemplateComponent(template: Template | null | undefined): Component | null {
  if (!template) return null;
  if (template.renderMode === 'schema') return markRaw(SchemaRenderer);
  const loader = builtinModules[moduleKey(template.folderPath)];
  if (!loader) return null;
  return markRaw(
    defineAsyncComponent(async () => ((await loader()) as { default: Component }).default)
  );
}

/** 组件附加 props:schema 模板需要 schema 本身;内置模板只认 colorShades */
export function templateExtraProps(template: Template | null | undefined): Record<string, unknown> {
  if (template?.renderMode === 'schema' && template.schemaConfig) {
    return { schema: template.schemaConfig };
  }
  return {};
}
