import { apiClient } from './http'
import type { Template, TemplateDraft, TemplateSchema } from "../types/template";
import { normalizeTemplate, normalizeTemplateList } from "../utils/templateMarket";
import type { PromptTemplate } from '../types/agent'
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

export async function getPromptTemplates() {
  const response = await apiClient.get("/prompt-templates");
  return response.data as PromptTemplate[];
}
