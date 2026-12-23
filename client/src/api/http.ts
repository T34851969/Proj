import axios from "axios";
import { message } from "ant-design-vue";
import { clearSession, getServerBase, getToken, getSessionUser } from "../utils/auth";

/** 规范化的 API 错误:调用方只需读 code/message */
export class ApiError extends Error {
  code: number;
  get detail() { return this.message }
  constructor(code: number, messageText: string, readonly businessCode?: string, readonly requestId?: string) {
    super(messageText);
    this.code = code;
    this.name = "ApiError";
  }
}

const FRIENDLY_STATUS_TEXT: Record<number, string> = {
  401: "未登录或登录已过期，请重新登录",
  403: "没有访问权限",
  404: "请求的资源不存在",
  409: "用户名已被注册",
  413: "上传文件过大(上限 20MB)",
  422: "输入格式不符合要求",
  429: "请求过于频繁，请稍后再试",
  500: "服务器内部错误，请稍后重试",
  502: "后端服务不可用或 LLM 未配置",
  504: "请求超时，请稍后重试",
};

export function normalizeApiError(status: number, body: unknown, fallback = '', requestId?: string) {
  const data = (body ?? {}) as { detail?: unknown; code?: unknown; requestId?: unknown }
  const detail = typeof data.detail === 'string' ? data.detail : ''
  return new ApiError(status, detail || FRIENDLY_STATUS_TEXT[status] || fallback || '请求失败',
    typeof data.code === 'string' ? data.code : undefined,
    typeof data.requestId === 'string' ? data.requestId : requestId)
}

export const apiClient = axios.create({
  timeout: 60000,
  headers: {
    "Content-Type": "application/json",
  },
});

// 请求拦截器:服务端地址(C/S 可配置,留空=同源)+ Bearer 令牌
apiClient.interceptors.request.use((config) => {
  config.baseURL = `${getServerBase()}/api`;
  const token = getToken();
  if (token) {
    config.headers["Authorization"] = `Bearer ${token}`;
  }
  return config;
});

let authBounced = false;

// 响应拦截器:统一错误规范化;登录态失效(401)清会话并跳转登录页
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status: number = error.response?.status ?? 0;
    const normalized = normalizeApiError(status, error.response?.data,
      error.request ? '网络异常，请检查服务端地址与网络' : error.message,
      error.response?.headers?.['x-request-id'])

    if (status === 401 && getToken() && !authBounced) {
      authBounced = true;
      clearSession();
      message.warning(FRIENDLY_STATUS_TEXT[401]);
      try {
        const { default: router } = await import("../router");
        await router.push({ name: "me" });
      } finally {
        setTimeout(() => (authBounced = false), 1000);
      }
    }
    return Promise.reject(normalized);
  }
);

// ---- AI 模型双模式:自带 Key(BYOK)时随请求携带,服务端当次转发不落库 ----
export function getUserLlm(): { apiUrl: string; apiKey: string; model: string } | undefined {
  if (localStorage.getItem("aiModelMode") !== "custom") return undefined;
  try {
    const cfg = JSON.parse(localStorage.getItem("aiCustomLlm") || "null");
    if (cfg?.apiUrl && cfg?.apiKey && cfg?.model) {
      return { apiUrl: cfg.apiUrl, apiKey: cfg.apiKey, model: cfg.model };
    }
  } catch { /* ignore */ }
  return undefined;
}

export async function getBackendHealth() {
  const response = await apiClient.get("/health");
  return response.data as { ok: boolean; now: string; provider: string; embedding?: string; auth?: string };
}

// 供 Worker 组装请求使用(工作线程无法读 localStorage)
export function getWorkerAuthContext() {
  return {
    serverBase: getServerBase(),
    token: getToken(),
    user: getSessionUser(),
    userLlm: getUserLlm(),
  };
}
