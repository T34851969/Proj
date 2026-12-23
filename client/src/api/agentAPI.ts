import axios from "axios";
import { message } from "ant-design-vue";
import type {
  GeneratedResumeData,
  GeneratedResumeResponse,
  KnowledgeBaseConfig,
  KnowledgeBaseConfigUpdate,
  KnowledgeDocument,
  PromptTemplate,
  ResumeGenerateRequest
} from "../types/agent";
import type { ProfileDetail, ProfileMeta, ProfileSnapshot } from "../types/profile";
import type { Template, TemplateDraft, TemplateSchema } from "../types/template";
import { normalizeTemplate, normalizeTemplateList } from "../utils/templateMarket";
import { clearSession, getServerBase, getToken, getSessionUser } from "../utils/auth";

/** 规范化的 API 错误:调用方只需读 code/message */
export class ApiError extends Error {
  code: number;
  constructor(code: number, messageText: string) {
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
    const detail: string | undefined = error.response?.data?.detail;
    const friendly =
      detail ||
      FRIENDLY_STATUS_TEXT[status] ||
      (error.request ? "网络异常，请检查服务端地址与网络" : error.message);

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
    return Promise.reject(new ApiError(status, friendly));
  }
);

// ------------------------------------------------------------------ 账号

export interface SessionPayload {
  token: string;
  expiresAt: string;
  username: string;
  role: "user" | "admin";
}

export async function registerAccount(payload: { username: string; password: string; email?: string; inviteCode?: string }) {
  const response = await apiClient.post("/auth/register", payload);
  return response.data as SessionPayload;
}

export async function loginAccount(payload: { username: string; password: string }) {
  const response = await apiClient.post("/auth/login", payload);
  return response.data as SessionPayload;
}

export async function logoutAccount() {
  try {
    await apiClient.post("/auth/logout");
  } finally {
    clearSession();
  }
}

export async function fetchMe() {
  const response = await apiClient.get("/auth/me");
  return response.data as { username: string; role: "user" | "admin"; email: string };
}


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

// ------------------------------------------------------------------ 简历档案

export async function listProfiles() {
  const response = await apiClient.get("/profiles");
  return response.data as ProfileMeta[];
}

export async function createProfile(payload: { name: string; remark?: string; data: ProfileSnapshot }) {
  const response = await apiClient.post("/profiles", payload);
  return response.data as ProfileDetail;
}

export async function fetchProfile(id: string) {
  const response = await apiClient.get(`/profiles/${id}`);
  return response.data as ProfileDetail;
}

export async function updateProfile(
  id: string,
  payload: { name?: string; remark?: string; data?: ProfileSnapshot }
) {
  const response = await apiClient.put(`/profiles/${id}`, payload);
  return response.data as ProfileDetail;
}

export async function removeProfile(id: string) {
  const response = await apiClient.delete(`/profiles/${id}`);
  return response.data as { removed: boolean };
}

// ------------------------------------------------------------------ 模型服务配置(admin)

export interface LlmConfig {
  apiUrl: string;
  model: string;
  hasKey: boolean;
  keyMasked: string;
  source: "env" | "runtime";
}

export interface LlmTestResult {
  ok: boolean;
  message: string;
  latencyMs: number;
}

export async function getLlmConfig() {
  const response = await apiClient.get("/llm-config");
  return response.data as LlmConfig;
}

export async function saveLlmConfig(payload: { apiUrl: string; apiKey?: string; model: string }) {
  const response = await apiClient.put("/llm-config", payload);
  return response.data as LlmConfig;
}

export async function clearLlmConfig() {
  const response = await apiClient.delete("/llm-config");
  return response.data as LlmConfig;
}

export async function testLlmConfig(payload: { apiUrl?: string; apiKey?: string; model?: string } = {}) {
  const response = await apiClient.post("/llm-config/test", payload);
  return response.data as LlmTestResult;
}

// ------------------------------------------------------------------ 运营后台(admin)

export interface AdminUser {
  id: number;
  username: string;
  email: string;
  role: "user" | "admin";
  disabled: boolean;
  createdAt: string;
  activeTokens: number;
}

export interface AdminStats {
  last30Days: Record<string, number>;
  generateProviders: Record<string, number>;
  generateDaily14d: Array<{ day: string; count: number }>;
  topUsers: Array<{ username: string; events: number }>;
}

export interface AdminEvent {
  id: number;
  at: string;
  userId: number | null;
  username: string;
  type: string;
  detail: string;
}

export async function fetchAdminUsers() {
  const response = await apiClient.get("/admin/users");
  return response.data as AdminUser[];
}

export async function setUserDisabled(id: number, disabled: boolean) {
  const response = await apiClient.patch(`/admin/users/${id}/status`, { disabled });
  return response.data as AdminUser[];
}

export async function resetUserPassword(id: number, newPassword: string) {
  const response = await apiClient.post(`/admin/users/${id}/reset-password`, { newPassword });
  return response.data as { ok: boolean };
}

export async function fetchAdminStats() {
  const response = await apiClient.get("/admin/stats");
  return response.data as AdminStats;
}

export async function fetchAdminEvents(limit = 100, offset = 0) {
  const response = await apiClient.get("/admin/events", { params: { limit, offset } });
  return response.data as AdminEvent[];
}

export async function changeMyPassword(oldPassword: string, newPassword: string) {
  const response = await apiClient.post("/auth/change-password", { oldPassword, newPassword });
  return response.data as { ok: boolean };
}

// ------------------------------------------------------------------ 模板管理(admin)

export async function fetchAdminTemplates() {
  const response = await apiClient.get("/admin/templates");
  return normalizeTemplateList(response.data);
}

export async function createAdminTemplate(payload: TemplateDraft) {
  const response = await apiClient.post("/admin/templates", { ...payload, renderMode: "schema" });
  return normalizeTemplate(response.data) as Template;
}

export async function updateAdminTemplate(
  id: string,
  payload: Partial<Omit<TemplateDraft, "schemaConfig">> & { schemaConfig?: TemplateSchema }
) {
  const response = await apiClient.put(`/admin/templates/${encodeURIComponent(id)}`, payload);
  return normalizeTemplate(response.data) as Template;
}

export async function deleteAdminTemplate(id: string) {
  const response = await apiClient.delete(`/admin/templates/${encodeURIComponent(id)}`);
  return response.data as { ok: boolean };
}

// ------------------------------------------------------------------ 业务

export async function getBackendHealth() {
  const response = await apiClient.get("/health");
  return response.data as { ok: boolean; now: string; provider: string; embedding?: string; auth?: string };
}

export async function getPromptTemplates() {
  const response = await apiClient.get("/prompt-templates");
  return response.data as PromptTemplate[];
}

export async function getKnowledgeBaseConfig() {
  const response = await apiClient.get("/knowledge-base/config");
  return response.data as KnowledgeBaseConfig;
}

export async function getKnowledgeDocuments() {
  const response = await apiClient.get("/knowledge-base/documents");
  return response.data as KnowledgeDocument[];
}

export async function createKnowledgeDocument(payload: Pick<KnowledgeDocument, "name" | "category" | "content">) {
  const response = await apiClient.post("/knowledge-base/documents", payload);
  return response.data as KnowledgeDocument;
}

export async function deleteKnowledgeDocument(documentId: string) {
  const response = await apiClient.delete(`/knowledge-base/documents/${documentId}`);
  return response.data as { removed: boolean };
}

export async function generateResume(payload: ResumeGenerateRequest) {
  const userLlm = getUserLlm();
  const response = await apiClient.post("/generate-resume", userLlm ? { ...payload, userLlm } : payload);
  return response.data as GeneratedResumeResponse;
}

export async function exportResumeDocx(payload: GeneratedResumeData) {
  const response = await apiClient.post("/export-resume/docx", payload, {
    responseType: "blob",
  });
  return response.data as Blob;
}

export async function updateKnowledgeBaseConfig(payload: KnowledgeBaseConfigUpdate) {
  const response = await apiClient.put("/knowledge-base/config", payload);
  return response.data as KnowledgeBaseConfig;
}

export async function uploadKnowledgeDocument(file: File) {
  const formData = new FormData();
  formData.append("file", file);
  const response = await apiClient.post("/knowledge-base/documents/upload", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });
  return response.data as KnowledgeDocument;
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
