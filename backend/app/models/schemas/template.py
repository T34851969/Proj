from __future__ import annotations

from typing import Any, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class PromptTemplate(BaseModel):
    id: str
    name: str
    style: str
    targetAudience: str
    description: str
    systemPrompt: str


# ---------------------------------------------------------------------------
# 模板市场(动态模板中心)
# ---------------------------------------------------------------------------

TemplateCategory = Literal["tech", "campus", "business", "creative"]
TemplateLayout = Literal["single-column", "two-column", "banner-header"]
TemplateRenderMode = Literal["builtin", "schema"]
TemplateStatus = Literal["published", "draft", "archived"]
SectionKeyLiteral = Literal[
    "personalInfo", "education", "projects", "workExperience", "skills", "honors", "summary"
]

_HEX_COLOR = r"^#[0-9a-fA-F]{6}$"


# Schema 配置下发到所有客户端渲染:未知字段一律拒绝,防止脏数据进库。
_STRICT = ConfigDict(extra="forbid")


class TemplateSchemaPalette(BaseModel):
    model_config = _STRICT

    primary: str = Field(..., pattern=_HEX_COLOR)
    secondary: str = Field(..., pattern=_HEX_COLOR)
    text: str = Field(default="#333333", pattern=_HEX_COLOR)
    muted: str = Field(default="#6b7280", pattern=_HEX_COLOR)
    background: str = Field(default="#ffffff", pattern=_HEX_COLOR)
    divider: str = Field(default="#e5e7eb", pattern=_HEX_COLOR)


class TemplateSchemaHeader(BaseModel):
    model_config = _STRICT

    style: Literal["left", "center", "banner"] = "left"
    showAvatar: bool = True
    avatarShape: Literal["circle", "rounded", "square"] = "circle"


class TemplateSchemaSectionTitle(BaseModel):
    model_config = _STRICT

    style: Literal["bar", "underline", "pill", "minimal"] = "underline"


class TemplateSchemaColumns(BaseModel):
    model_config = _STRICT

    sidebarWidth: int = Field(default=32, ge=26, le=42)  # 侧栏宽度百分比
    sidebarPosition: Literal["left", "right"] = "left"
    sidebarSections: List[SectionKeyLiteral] = Field(
        default_factory=lambda: ["personalInfo", "education", "skills"], max_length=7
    )
    sidebarTone: Literal["filled", "tinted", "plain"] = "tinted"

    @field_validator("sidebarSections")
    @classmethod
    def unique_sections(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("sidebarSections 不能包含重复分区")
        return v


class TemplateSchemaTypography(BaseModel):
    model_config = _STRICT

    fontFamily: Literal["sans", "serif", "rounded", "mono"] = "sans"
    fontSize: int = Field(default=14, ge=12, le=18)
    lineHeight: float = Field(default=1.6, ge=1.2, le=2.2)


class TemplateSchemaSpacing(BaseModel):
    model_config = _STRICT

    paragraph: int = Field(default=8, ge=0, le=30)
    section: int = Field(default=16, ge=0, le=30)
    pagePaddingX: int = Field(default=36, ge=0, le=65)
    pagePaddingY: int = Field(default=28, ge=0, le=35)


class TemplateSchemaConfig(BaseModel):
    model_config = _STRICT

    version: Literal[1] = 1
    layout: TemplateLayout
    palette: TemplateSchemaPalette
    header: TemplateSchemaHeader = Field(default_factory=TemplateSchemaHeader)
    sectionTitle: TemplateSchemaSectionTitle = Field(default_factory=TemplateSchemaSectionTitle)
    columns: TemplateSchemaColumns = Field(default_factory=TemplateSchemaColumns)
    typography: TemplateSchemaTypography = Field(default_factory=TemplateSchemaTypography)
    spacing: TemplateSchemaSpacing = Field(default_factory=TemplateSchemaSpacing)


class ResumeTemplate(BaseModel):
    """模板市场条目。旧客户端只读 id/name/description/folderPath/thumbnail/author/link,均保留。"""

    id: str
    name: str
    description: str
    category: TemplateCategory
    tags: List[str]
    layout: TemplateLayout
    renderMode: TemplateRenderMode
    folderPath: str
    schemaConfig: Optional[TemplateSchemaConfig]
    thumbnail: str
    author: str
    link: str
    status: TemplateStatus
    sortOrder: int
    usageCount: int
    createdAt: str
    updatedAt: str


_TAG_LIST = Field(default_factory=list, max_length=8)


class TemplateCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=40)
    description: str = Field(default="", max_length=200)
    category: TemplateCategory = "campus"
    tags: List[str] = _TAG_LIST
    layout: TemplateLayout = "single-column"
    renderMode: TemplateRenderMode = "schema"
    folderPath: str = Field(default="", max_length=64, pattern=r"^[A-Za-z0-9_-]*$")
    schemaConfig: Optional[dict[str, Any]] = None
    thumbnail: str = Field(default="", max_length=300_000)
    author: str = Field(default="", max_length=40)
    link: str = Field(default="", max_length=300)
    status: TemplateStatus = "draft"
    sortOrder: int = Field(default=100, ge=0, le=100_000)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, v: list[str]) -> list[str]:
        return _clean_tags(v)


class TemplateUpdateRequest(BaseModel):
    """部分更新:未提供的字段保持原值。renderMode / folderPath 创建后不可改。"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=40)
    description: Optional[str] = Field(default=None, max_length=200)
    category: Optional[TemplateCategory] = None
    tags: Optional[List[str]] = Field(default=None, max_length=8)
    layout: Optional[TemplateLayout] = None
    schemaConfig: Optional[dict[str, Any]] = None
    thumbnail: Optional[str] = Field(default=None, max_length=300_000)
    author: Optional[str] = Field(default=None, max_length=40)
    link: Optional[str] = Field(default=None, max_length=300)
    status: Optional[TemplateStatus] = None
    sortOrder: Optional[int] = Field(default=None, ge=0, le=100_000)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        return None if v is None else _clean_tags(v)


class TemplateUsageResponse(BaseModel):
    id: str
    usageCount: int
    counted: bool


def _clean_tags(v: list[str]) -> list[str]:
    out: list[str] = []
    for tag in v:
        tag = str(tag).strip()
        if not tag:
            continue
        if len(tag) > 16:
            raise ValueError("单个标签不超过 16 个字符")
        if tag not in out:
            out.append(tag)
    return out
