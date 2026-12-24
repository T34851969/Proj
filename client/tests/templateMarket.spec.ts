import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import {
  filterTemplates,
  isExternalThumbnail,
  normalizeSchema,
  normalizeTemplate,
  normalizeTemplateList,
  schemaToResumeSetting,
} from "../src/utils/templateMarket";
import { createDefaultSchema } from "../src/constants/templateMarket";
import { toResumeView } from "../src/template/schema/resumeView";

const bundled = JSON.parse(readFileSync(resolve(__dirname, "../public/templates.json"), "utf-8"));

describe("normalizeTemplate", () => {
  it("accepts legacy entries (pre-market format) as builtin", () => {
    const t = normalizeTemplate({
      id: "202503",
      name: "简洁模板-双栏",
      description: "AI构建的简洁双栏简历模板",
      folderPath: "templateC",
      thumbnail: "preview.jpg",
      author: "AI",
      link: "https://github.com/weidong-repo",
    });
    expect(t).not.toBeNull();
    expect(t!.renderMode).toBe("builtin");
    expect(t!.layout).toBe("two-column");
    expect(t!.category).toBe("campus");
    expect(t!.schemaConfig).toBeNull();
    expect(t!.status).toBe("published");
  });

  it("drops builtin entries without folderPath and entries without id", () => {
    expect(normalizeTemplate({ id: "x", name: "y" })).toBeNull();
    expect(normalizeTemplate({ name: "y", folderPath: "templateA" })).toBeNull();
    expect(normalizeTemplate("garbage")).toBeNull();
  });

  it("schema entries take layout from schemaConfig and clear folderPath", () => {
    const t = normalizeTemplate({
      id: "tpl-1",
      name: "云端",
      renderMode: "schema",
      layout: "single-column",
      folderPath: "templateA",
      schemaConfig: { layout: "banner-header", palette: { primary: "#112233", secondary: "#445566" } },
    });
    expect(t!.layout).toBe("banner-header");
    expect(t!.folderPath).toBe("");
    expect(t!.schemaConfig!.palette.primary).toBe("#112233");
  });

  it("dedupes ids in a list", () => {
    const list = normalizeTemplateList([
      { id: "1", folderPath: "templateA" },
      { id: "1", folderPath: "templateB" },
    ]);
    expect(list).toHaveLength(1);
    expect(list[0].folderPath).toBe("templateA");
  });
});

describe("normalizeSchema (defensive)", () => {
  it("fills defaults for missing parts", () => {
    expect(normalizeSchema({})).toEqual(createDefaultSchema());
  });

  it("rejects non-hex colors, unknown enums and out-of-range numbers", () => {
    const s = normalizeSchema({
      layout: "three-column",
      palette: { primary: "red;background:url(x)", secondary: "#00ff00" },
      sectionTitle: { style: "neon" },
      typography: { fontSize: 99, lineHeight: 0.1, fontFamily: "comic" },
      columns: { sidebarWidth: 80, sidebarSections: ["skills", "skills", "bogus"] },
    });
    const d = createDefaultSchema();
    expect(s.layout).toBe(d.layout);
    expect(s.palette.primary).toBe(d.palette.primary);
    expect(s.palette.secondary).toBe("#00ff00");
    expect(s.sectionTitle.style).toBe(d.sectionTitle.style);
    expect(s.typography.fontSize).toBe(18);
    expect(s.typography.lineHeight).toBe(1.2);
    expect(s.typography.fontFamily).toBe("sans");
    expect(s.columns.sidebarWidth).toBe(42);
    expect(s.columns.sidebarSections).toEqual(["skills"]);
  });
});

describe("filterTemplates", () => {
  const list = normalizeTemplateList(bundled);

  it("bundled offline list keeps the 4 builtin ids and ships schema templates", () => {
    const ids = list.map((t) => t.id);
    expect(ids.slice(0, 4)).toEqual(["202501", "202502", "202503", "202504"]);
    expect(list.filter((t) => t.renderMode === "schema").length).toBeGreaterThanOrEqual(2);
    expect(new Set(list.map((t) => t.name)).size).toBe(list.length);
  });

  it("filters by category, layout and keyword", () => {
    expect(filterTemplates(list, { category: "tech" }).every((t) => t.category === "tech")).toBe(true);
    expect(filterTemplates(list, { layout: "two-column" }).map((t) => t.id).sort()).toEqual(["202503", "202602"]);
    expect(filterTemplates(list, { q: "墨绿" }).map((t) => t.id)).toEqual(["202602"]);
    expect(filterTemplates(list, { q: "云端" }).every((t) => t.renderMode === "schema")).toBe(true);
    expect(filterTemplates(list, { category: "all", layout: "all" })).toHaveLength(list.length);
  });

  it("sorts by popularity with sortOrder as tie-breaker", () => {
    const withUsage = list.map((t) => ({ ...t, usageCount: t.id === "202603" ? 9 : t.id === "202502" ? 3 : 0 }));
    const sorted = filterTemplates(withUsage, { sort: "popular" }).map((t) => t.id);
    expect(sorted.slice(0, 3)).toEqual(["202603", "202502", "202501"]);
  });
});

describe("helpers", () => {
  it("only treats http(s) and data:image as external thumbnails", () => {
    expect(isExternalThumbnail("https://a.com/x.png")).toBe(true);
    expect(isExternalThumbnail("data:image/png;base64,AAAA")).toBe(true);
    expect(isExternalThumbnail("preview.jpg")).toBe(false);
    expect(isExternalThumbnail("javascript:alert(1)")).toBe(false);
  });

  it("maps schema presets onto resume settings", () => {
    const s = createDefaultSchema();
    expect(schemaToResumeSetting(s)).toEqual({
      themeColor1: s.palette.primary,
      themeColor2: s.palette.secondary,
      fontSize: s.typography.fontSize,
      paragraphSpacing: s.spacing.paragraph,
      sectionSpacing: s.spacing.section,
      padding_left_right: s.spacing.pagePaddingX,
      padding_top_bottom: s.spacing.pagePaddingY,
    });
  });

  it("toResumeView tolerates partial data", () => {
    const v = toResumeView({ personalInfo: { name: "张三" }, skills: "oops", sectionOrder: ["summary"] });
    expect(v.personalInfo.name).toBe("张三");
    expect(v.personalInfo.email).toBe("");
    expect(v.skills).toEqual([]);
    expect(v.sectionOrder[0]).toBe("summary");
    expect(v.sectionOrder).toHaveLength(7);
  });
});
