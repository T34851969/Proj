import { beforeEach, describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import SchemaRenderer from "../src/template/SchemaRenderer.vue";
import { normalizeTemplateList } from "../src/utils/templateMarket";
import { useResumeStore } from "../src/store/useResumeStore";
import type { TemplateSchema } from "../src/types/template";

const bundled = normalizeTemplateList(
  JSON.parse(readFileSync(resolve(__dirname, "../public/templates.json"), "utf-8"))
);
const schemaTemplates = bundled.filter((t) => t.renderMode === "schema");

const sample = {
  personalInfo: {
    name: "张三",
    applicationPosition: "前端工程师",
    phone: "13800000000",
    email: "zhangsan@example.com",
    avatar: "",
  },
  education: [{ id: 1, school: "深圳技术大学", degree: "本科", major: "软件工程", startDate: "2022-09", endDate: "" }],
  workExperience: [{ id: 2, company: "", position: "", startDate: "", endDate: "", description: "" }],
  skills: [{ id: 3, skillName: "**Vue 3** / TypeScript" }],
  projects: [
    {
      id: 4,
      projectName: "AI 简历",
      role: "负责人",
      startDate: "2026-01",
      endDate: "2026-06",
      briefIntroduction: "简介",
      description: '<img src=x onerror="alert(1)"><script>alert(2)</script>- 要点',
    },
  ],
  honors: [{ id: 5, honorName: "一等奖学金", date: "2025", description: "" }],
  summary: "热爱编程",
  sectionOrder: ["summary", "personalInfo", "education", "projects", "workExperience", "skills", "honors"],
};

const mountWith = (schema: TemplateSchema, props: Record<string, unknown> = {}) =>
  mount(SchemaRenderer, { props: { schema, data: sample, ...props } });

describe("SchemaRenderer", () => {
  beforeEach(() => {
    localStorage.clear();
    setActivePinia(createPinia());
  });

  it("ships one seed per layout", () => {
    expect(new Set(schemaTemplates.map((t) => t.layout))).toEqual(
      new Set(["single-column", "two-column", "banner-header"])
    );
  });

  it.each(schemaTemplates.map((t) => [t.layout, t] as const))("renders %s seed", (_layout, template) => {
    const wrapper = mountWith(template.schemaConfig!, { preset: true });
    const html = wrapper.html();
    expect(html).toContain("张三");
    expect(html).toContain("深圳技术大学");
    expect(html).toContain("<strong>Vue 3</strong>");
    // 空的工作经历记录不渲染标题
    expect(html).not.toContain("工作经历");
    expect(wrapper.find(".sr-page").classes()).toContain(`sr-layout--${template.layout}`);
    if (template.layout === "banner-header") {
      expect(wrapper.find(".sr-banner").exists()).toBe(true);
    }
    if (template.layout === "two-column") {
      expect(wrapper.find(".sr-sidebar").text()).toContain("张三");
    }
    if (template.layout === "single-column") {
      expect(wrapper.find(".sr-sidebar").exists()).toBe(false);
    }
  });

  it("sanitizes rich text (no script / event handlers)", () => {
    const html = mountWith(schemaTemplates[0].schemaConfig!).html();
    expect(html).not.toContain("<script");
    expect(html).not.toContain("onerror");
  });

  it("follows user sectionOrder in the main column", () => {
    const single = schemaTemplates.find((t) => t.layout === "single-column")!;
    const wrapper = mountWith(single.schemaConfig!);
    const blocks = wrapper.findAll(".sr-main > *").map((el) => el.classes().join(" "));
    expect(blocks[0]).toContain("sr-section--summary");
    expect(blocks[1]).toContain("sr-profile");
  });

  it("uses user settings when not in preset mode, schema presets otherwise", () => {
    const schema = schemaTemplates[0].schemaConfig!;
    const store = useResumeStore();
    store.resumeSetting = { ...store.resumeSetting, themeColor1: "#ff0000", fontSize: 17 };
    const live = mountWith(schema).find(".sr-page").attributes("style")!;
    expect(live).toContain("--sr-primary: #ff0000");
    expect(live).toContain("--sr-fs: 17px");
    const preset = mountWith(schema, { preset: true }).find(".sr-page").attributes("style")!;
    expect(preset).toContain(`--sr-primary: ${schema.palette.primary}`);
    expect(preset).toContain(`--sr-fs: ${schema.typography.fontSize}px`);
  });
});
