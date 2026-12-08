"""Seed data for the template market (imported once on first startup).

Two families:

- ``builtin``: the four Vue templates shipped inside every client build
  (templateA–D, IDs 202501–202504). IDs and folderPath are frozen forever:
  existing users persist ``resumeSetting.currentTemplate`` as these IDs.
- ``schema``: cloud templates rendered by the client's generic
  ``SchemaRenderer`` from ``schemaConfig`` alone — no client release needed.

``client/public/templates.json`` mirrors this list (offline fallback);
``tests/test_template_market.py`` asserts the two stay in sync.
"""

from __future__ import annotations

from typing import Any

PROJECT_LINK = "https://github.com/weidong-repo"

BUILTIN_SEEDS: list[dict[str, Any]] = [
    {
        "id": "202501",
        "name": "经典单栏",
        "description": "主题色标题条 + 单栏信息流,版面克制,适合大多数校招岗位。",
        "category": "campus",
        "tags": ["单栏", "通用", "简约"],
        "layout": "single-column",
        "folderPath": "templateA",
        "author": "吃猫的鱼",
        "sortOrder": 10,
    },
    {
        "id": "202502",
        "name": "清爽单栏",
        "description": "留白更足的单栏排版,弱化装饰、突出内容层次。",
        "category": "business",
        "tags": ["单栏", "留白", "正式"],
        "layout": "single-column",
        "folderPath": "templateB",
        "author": "AI",
        "sortOrder": 20,
    },
    {
        "id": "202503",
        "name": "深色侧栏双栏",
        "description": "左侧主题色侧栏承载个人信息/教育/技能,右侧专注经历,信息密度高。",
        "category": "creative",
        "tags": ["双栏", "侧栏", "高密度"],
        "layout": "two-column",
        "folderPath": "templateC",
        "author": "AI",
        "sortOrder": 30,
    },
    {
        "id": "202504",
        "name": "图标信息单栏",
        "description": "联系方式与分区标题配图标,技术栈与项目经历一目了然。",
        "category": "tech",
        "tags": ["单栏", "图标", "技术"],
        "layout": "single-column",
        "folderPath": "templateD",
        "author": "AI",
        "sortOrder": 40,
    },
]

SCHEMA_SEEDS: list[dict[str, Any]] = [
    {
        "id": "202601",
        "name": "极客蓝 · 技术单栏",
        "description": "云端动态模板:左对齐页眉 + 竖条标题,适合研发/算法岗突出项目与技术栈。",
        "category": "tech",
        "tags": ["单栏", "技术", "云端"],
        "layout": "single-column",
        "sortOrder": 50,
        "schemaConfig": {
            "version": 1,
            "layout": "single-column",
            "palette": {
                "primary": "#2563eb",
                "secondary": "#0ea5e9",
                "text": "#1f2937",
                "muted": "#6b7280",
                "background": "#ffffff",
                "divider": "#e5e7eb",
            },
            "header": {"style": "left", "showAvatar": True, "avatarShape": "rounded"},
            "sectionTitle": {"style": "bar"},
            "columns": {
                "sidebarWidth": 32,
                "sidebarPosition": "left",
                "sidebarSections": ["personalInfo", "education", "skills"],
                "sidebarTone": "tinted",
            },
            "typography": {"fontFamily": "sans", "fontSize": 14, "lineHeight": 1.6},
            "spacing": {"paragraph": 6, "section": 14, "pagePaddingX": 40, "pagePaddingY": 30},
        },
    },
    {
        "id": "202602",
        "name": "墨绿书卷 · 商务双栏",
        "description": "云端动态模板:左侧填充色侧栏 + 衬线字体,沉稳正式,适合商科/咨询/管培。",
        "category": "business",
        "tags": ["双栏", "衬线", "云端"],
        "layout": "two-column",
        "sortOrder": 60,
        "schemaConfig": {
            "version": 1,
            "layout": "two-column",
            "palette": {
                "primary": "#1f5f4a",
                "secondary": "#c8a456",
                "text": "#1f2a24",
                "muted": "#5f6b66",
                "background": "#ffffff",
                "divider": "#dfe6e2",
            },
            "header": {"style": "center", "showAvatar": True, "avatarShape": "circle"},
            "sectionTitle": {"style": "underline"},
            "columns": {
                "sidebarWidth": 33,
                "sidebarPosition": "left",
                "sidebarSections": ["personalInfo", "education", "skills", "honors"],
                "sidebarTone": "filled",
            },
            "typography": {"fontFamily": "serif", "fontSize": 14, "lineHeight": 1.65},
            "spacing": {"paragraph": 6, "section": 14, "pagePaddingX": 30, "pagePaddingY": 30},
        },
    },
    {
        "id": "202603",
        "name": "暖阳通栏 · 创意校招",
        "description": "云端动态模板:顶部主题色通栏页眉 + 胶囊标题,活泼醒目,适合运营/设计/校招通投。",
        "category": "creative",
        "tags": ["通栏", "活泼", "云端"],
        "layout": "banner-header",
        "sortOrder": 70,
        "schemaConfig": {
            "version": 1,
            "layout": "banner-header",
            "palette": {
                "primary": "#e8590c",
                "secondary": "#fab005",
                "text": "#2b2b2b",
                "muted": "#7a6f66",
                "background": "#ffffff",
                "divider": "#f1e3d8",
            },
            "header": {"style": "banner", "showAvatar": True, "avatarShape": "circle"},
            "sectionTitle": {"style": "pill"},
            "columns": {
                "sidebarWidth": 32,
                "sidebarPosition": "right",
                "sidebarSections": ["skills", "honors"],
                "sidebarTone": "tinted",
            },
            "typography": {"fontFamily": "rounded", "fontSize": 14, "lineHeight": 1.6},
            "spacing": {"paragraph": 6, "section": 14, "pagePaddingX": 40, "pagePaddingY": 26},
        },
    },
]


def seed_rows() -> list[dict[str, Any]]:
    """Full records (defaults filled) for the initial import."""
    rows: list[dict[str, Any]] = []
    for item in BUILTIN_SEEDS:
        rows.append(
            {
                **item,
                "renderMode": "builtin",
                "schemaConfig": None,
                "thumbnail": "preview.jpg",
                "link": PROJECT_LINK,
                "status": "published",
            }
        )
    for item in SCHEMA_SEEDS:
        rows.append(
            {
                **item,
                "renderMode": "schema",
                "folderPath": "",
                "thumbnail": "",
                "author": "运营精选",
                "link": "",
                "status": "published",
            }
        )
    return rows
