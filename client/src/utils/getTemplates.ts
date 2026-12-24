import type { Template } from '../types/template';
import { getServerBase, getToken } from './auth';
import { normalizeTemplateList } from './templateMarket';
import { isBuiltinAvailable } from '../template/registry';

const CACHE_KEY = 'templates.cache.v1';

let bundledCache: Template[] | null = null;

async function getBundled(): Promise<Template[]> {
  if (bundledCache === null) {
    try {
      const response = await fetch('/templates.json');
      bundledCache = response.ok ? normalizeTemplateList(await response.json()) : [];
    } catch {
      bundledCache = [];
    }
  }
  return bundledCache ?? [];
}

function readCache(): Template[] {
  try {
    return normalizeTemplateList(JSON.parse(localStorage.getItem(CACHE_KEY) || '[]'));
  } catch {
    return [];
  }
}

function writeCache(list: Template[]) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(list));
  } catch { /* 存储满/隐私模式:缓存仅是加速与离线兜底,忽略 */ }
}

function authHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/** 内置模板只保留本客户端确有组件的条目(服务端可能比客户端新) */
const usable = (list: Template[]) =>
  list.filter((t) => t.renderMode === 'schema' || isBuiltinAvailable(t.folderPath));

/**
 * 模板列表:优先取服务端(运营后台增删改即时同步,云端 schema 模板免发版上新),
 * 成功后写本地缓存;服务端不可用/为空时依次回退本地缓存 → 随客户端打包的列表(离线桌面端可用)。
 */
export const getTemplates = async (): Promise<Template[]> => {
  const base = getServerBase();
  try {
    const response = await fetch(`${base}/api/templates`, { headers: authHeaders() });
    if (response.ok) {
      const list = usable(normalizeTemplateList(await response.json()));
      if (list.length > 0) {
        writeCache(list);
        return list;
      }
    }
  } catch { /* 回退缓存/打包列表 */ }
  const cached = usable(readCache());
  if (cached.length > 0) return cached;
  return usable(await getBundled());
};

/** 上报模板使用(计数用,失败静默;服务端自带去重防刷) */
export const reportTemplateUse = async (id: string): Promise<number | null> => {
  try {
    const response = await fetch(
      `${getServerBase()}/api/templates/${encodeURIComponent(id)}/use`,
      { method: 'POST', headers: authHeaders() }
    );
    if (!response.ok) return null;
    const body = await response.json();
    return typeof body?.usageCount === 'number' ? body.usageCount : null;
  } catch {
    return null;
  }
};
