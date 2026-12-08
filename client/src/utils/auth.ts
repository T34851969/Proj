/**
 * 登录会话与服务端地址的存取(单一数据源,供 store / api / worker 共用)。
 * 令牌为 C/S 模式凭证;服务端地址留空 = 同源(web 模式与开发代理)。
 */

const TOKEN_KEY = "auth.token";
const USER_KEY = "auth.user"; // JSON: {username, role, email}
const SERVER_URL_KEY = "server.url";
const SKIPPED_KEY = "auth.skipped"; // 匿名模式(迁移期 AUTH_MODE=optional)记住跳过

export interface SessionUser {
  username: string;
  role: "user" | "admin";
  email?: string;
}

function safeGet(key: string): string {
  try {
    return localStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
}

function safeSet(key: string, value: string): void {
  try {
    if (value) {
      localStorage.setItem(key, value);
    } else {
      localStorage.removeItem(key);
    }
  } catch {
    /* storage 不可用时静默 */
  }
}

// ---------------------------------------------------------------- 会话

export function getToken(): string {
  return safeGet(TOKEN_KEY);
}

export function getSessionUser(): SessionUser | null {
  const raw = safeGet(USER_KEY);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as SessionUser;
    return parsed?.username ? parsed : null;
  } catch {
    return null;
  }
}

/** 会话变更广播(登录/退出/令牌失效),供 useSessionUser 等 UI 层即时刷新角色 */
export const SESSION_CHANGED_EVENT = "auth:session-changed";

function notifySessionChanged(): void {
  if (typeof window === "undefined") return;
  try {
    window.dispatchEvent(new Event(SESSION_CHANGED_EVENT));
  } catch {
    /* worker 等无 window 环境静默 */
  }
}

export function saveSession(token: string, user: SessionUser): void {
  safeSet(TOKEN_KEY, token);
  safeSet(USER_KEY, JSON.stringify(user));
  safeSet(SKIPPED_KEY, ""); // 登录即清除匿名标记
  notifySessionChanged();
}

export function clearSession(): void {
  safeSet(TOKEN_KEY, "");
  safeSet(USER_KEY, "");
  notifySessionChanged();
}

export function hasSession(): boolean {
  return Boolean(getToken() && getSessionUser());
}

// ------------------------------------------------------------ 匿名模式

export function hasSkippedAuth(): boolean {
  return safeGet(SKIPPED_KEY) === "1";
}

export function markAuthSkipped(): void {
  safeSet(SKIPPED_KEY, "1");
}


// ---------------------------------------------------------- 服务端地址

export function isTauriEnv(): boolean {
  return (
    typeof window !== "undefined" &&
    Boolean(
      (window as unknown as { __TAURI_INTERNALS__?: unknown }).__TAURI_INTERNALS__ ||
      (window as unknown as { __TAURI__?: unknown }).__TAURI__
    )
  );
}

const AUTO_SERVER_KEY = "server.auto"; // 桌面壳注入的本机后端地址(backend_info)
let autoServerBase = safeGet(AUTO_SERVER_KEY);

/** Tauri 壳启动时注入后端地址(main.ts bootstrap 调用) */
export function setAutoServerBase(url: string): void {
  autoServerBase = url.replace(/\/+$/, "");
  safeSet(AUTO_SERVER_KEY, autoServerBase);
}

/** 桌面壳自动注入的本机后端地址(未注入时为空) */
export function getAutoServerBase(): string {
  return autoServerBase;
}

/** 用户手动配置的服务端地址(留空表示未手动覆盖) */
export function getConfiguredServerBase(): string {
  return normalizeServerUrl(safeGet(SERVER_URL_KEY));
}

export function getServerBase(): string {
  // 用户手填的地址优先(连接自建服务端),其次是桌面壳注入的本机后端。
  // 移动端壳注入为空 → 未配置时返回空串,请求将失败并由健康指示引导配置服务器地址。
  const configured = getConfiguredServerBase();
  if (configured) return configured;
  return autoServerBase;
}

/** 容错:用户填地址漏了协议前缀时自动补 http:// */
function normalizeServerUrl(url: string): string {
  const trimmed = url.replace(/\/+$/, "");
  if (!trimmed) return "";
  if (/^https?:\/\//i.test(trimmed)) return trimmed;
  return `http://${trimmed}`;
}

export function setServerBase(url: string): void {
  safeSet(SERVER_URL_KEY, url.trim());
}
