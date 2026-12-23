"""Pydantic models for request/response schemas."""

from __future__ import annotations

import re
from typing import Any, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator


class PromptTemplate(BaseModel):
    id: str
    name: str
    style: str
    targetAudience: str
    description: str
    systemPrompt: str


class KnowledgeBaseConfig(BaseModel):
    chunkSize: int
    chunkOverlap: int
    retrievalTopK: int
    matchAlgorithm: str
    embeddingProvider: str


class KnowledgeBaseConfigUpdate(BaseModel):
    chunkSize: int = Field(..., ge=50, le=2000)
    chunkOverlap: int = Field(..., ge=0, le=500)
    retrievalTopK: int = Field(..., ge=1, le=100)
    matchAlgorithm: Literal["token-overlap", "vector-cosine", "hybrid-rrf"]
    embeddingProvider: Literal["local"]

    @model_validator(mode="after")
    def _overlap_below_chunk_size(self) -> "KnowledgeBaseConfigUpdate":
        # chunk_text() raises on overlap >= chunkSize; rejecting it here keeps a bad
        # config from turning every RAG-enabled generation into a 500.
        if self.chunkOverlap >= self.chunkSize:
            raise ValueError("chunkOverlap must be less than chunkSize")
        return self


class KnowledgeDocument(BaseModel):
    id: str
    name: str
    category: str
    content: str
    createdAt: str


class KnowledgeDocumentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="", max_length=100)
    content: str = Field(..., min_length=1, max_length=500_000)


class StudentEducationInput(BaseModel):
    school: str = ""
    degree: str = ""
    major: str = ""
    startDate: str = ""
    endDate: str = ""


class StudentWorkInput(BaseModel):
    company: str = ""
    position: str = ""
    startDate: str = ""
    endDate: str = ""
    description: str = ""


class StudentProjectInput(BaseModel):
    projectName: str = ""
    role: str = ""
    startDate: str = ""
    endDate: str = ""
    briefIntroduction: str = ""
    description: str = ""


class UserLlmConfig(BaseModel):
    """用户自带模型配置(BYOK):仅当次请求转发,服务端不落库不记明文。"""
    apiUrl: str = Field(..., max_length=512)
    apiKey: str = Field(..., min_length=1, max_length=512)
    model: str = Field(..., min_length=1, max_length=128)


class ResumeGenerateRequest(BaseModel):
    name: str = ""
    gender: str = ""
    age: str = ""
    phone: str = ""
    email: str = ""
    website: str = ""
    school: str = ""
    major: str = ""
    degree: str = ""
    politicalStatus: str = ""
    applicationPosition: str = ""
    targetRole: str = ""
    targetIndustry: str = ""
    ranking: str = ""
    courses: str = Field(default="", max_length=5_000)
    skillsText: str = Field(default="", max_length=5_000)
    honorsText: str = Field(default="", max_length=5_000)
    interests: str = Field(default="", max_length=2_000)
    selfIntroduction: str = Field(default="", max_length=10_000)
    templateId: str = ""
    enableRag: bool = True
    retrievalTopK: Optional[int] = Field(default=None, ge=1, le=100)
    wordCount: int = Field(default=800, ge=300, le=2000)
    educationExperiences: List[StudentEducationInput] = []
    workExperiences: List[StudentWorkInput] = []
    projectExperiences: List[StudentProjectInput] = []
    userLlm: Optional[UserLlmConfig] = Field(default=None, description="用户自带模型配置(可选)")


def _none_to_empty(v: Any, info: ValidationInfo) -> Any:
    """LLM/前端数据里显式 null 一律按空串处理,避免校验 500。"""
    if v is None and info.field_name != "id":
        return ""
    return v


class PersonalInfo(BaseModel):
    name: str = ""
    gender: str = ""
    phone: str = ""
    email: str = ""
    university: str = ""
    politicalStatus: str = ""
    website: str = ""
    avatar: str = ""
    major: str = ""
    applicationPosition: str = ""
    age: str = ""

    _coerce = field_validator("*", mode="before")(_none_to_empty)


class EducationItem(BaseModel):
    id: int
    school: str = ""
    degree: str = ""
    major: str = ""
    startDate: str = ""
    endDate: str = ""

    _coerce = field_validator("*", mode="before")(_none_to_empty)


class WorkExperienceItem(BaseModel):
    id: int
    company: str = ""
    position: str = ""
    startDate: str = ""
    endDate: str = ""
    description: str = ""

    _coerce = field_validator("*", mode="before")(_none_to_empty)


class SkillItem(BaseModel):
    id: int
    skillName: str = ""

    _coerce = field_validator("*", mode="before")(_none_to_empty)


class ProjectItem(BaseModel):
    id: int
    projectName: str = ""
    role: str = ""
    startDate: str = ""
    endDate: str = ""
    briefIntroduction: str = ""
    description: str = ""

    _coerce = field_validator("*", mode="before")(_none_to_empty)


class HonorItem(BaseModel):
    id: int
    honorName: str = ""
    date: str = ""
    description: str = ""

    _coerce = field_validator("*", mode="before")(_none_to_empty)


class GeneratedResumeData(BaseModel):
    personalInfo: PersonalInfo
    education: List[EducationItem]
    workExperience: List[WorkExperienceItem]
    skills: List[SkillItem]
    projects: List[ProjectItem]
    honors: List[HonorItem]
    summary: str = ""


class KnowledgeHit(BaseModel):
    documentId: str
    documentName: str
    category: str
    score: float
    # Leading excerpt of the matched chunk (~120 chars) so users can see what was referenced
    snippet: Optional[str] = None


class GeneratedResumeMeta(BaseModel):
    provider: Literal["llm", "local-fallback"]
    templateId: str
    templateName: str
    knowledgeHits: List[KnowledgeHit] = []
    fallbackReason: str = ""


class GeneratedResumeResponse(BaseModel):
    resumeData: GeneratedResumeData
    meta: GeneratedResumeMeta


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(..., min_length=1, description="对话消息列表")
    stream: bool = Field(default=True, description="是否流式返回")
    userLlm: Optional[UserLlmConfig] = Field(default=None, description="用户自带模型配置(可选)")


class HealthResponse(BaseModel):
    ok: bool
    now: str
    provider: str
    embedding: str = "unknown"
    auth: str = "disabled"


# ---------------------------------------------------------------------------
# 账号与鉴权(C/S 商业模式)
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=4, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    password: str = Field(..., min_length=8, max_length=128)
    email: str = Field(default="", max_length=254)
    inviteCode: str = Field(default="", max_length=64)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"[0-9]", v):
            raise ValueError("密码须同时包含字母和数字")
        return v


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=32)
    password: str = Field(..., min_length=1, max_length=128)


class AuthResponse(BaseModel):
    token: str
    expiresAt: str
    username: str
    role: Literal["user", "admin"]


class AuthMeResponse(BaseModel):
    username: str
    role: Literal["user", "admin"]
    email: str = ""


class ProfileCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    remark: str = Field(default="", max_length=200)
    data: dict[str, Any]


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    remark: Optional[str] = Field(default=None, max_length=200)
    data: Optional[dict[str, Any]] = None


class ProfileMeta(BaseModel):
    id: str
    name: str
    remark: str
    createdAt: str
    updatedAt: str


class ProfileDetail(ProfileMeta):
    data: dict[str, Any]


class LlmConfigResponse(BaseModel):
    apiUrl: str
    model: str
    hasKey: bool
    keyMasked: str
    source: Literal["env", "runtime"]


class LlmConfigUpdate(BaseModel):
    apiUrl: str = Field(..., max_length=512)
    apiKey: str = Field(default="", max_length=512)
    model: str = Field(..., max_length=128)


class LlmTestRequest(BaseModel):
    apiUrl: str = Field(default="", max_length=512)
    apiKey: str = Field(default="", max_length=512)
    model: str = Field(default="", max_length=128)


class LlmTestResult(BaseModel):
    ok: bool
    message: str
    latencyMs: int


class ChangePasswordRequest(BaseModel):
    oldPassword: str = Field(..., min_length=1, max_length=128)
    newPassword: str = Field(..., min_length=8, max_length=128)

    @field_validator("newPassword")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"[0-9]", v):
            raise ValueError("密码须同时包含字母和数字")
        return v


class AdminUser(BaseModel):
    id: int
    username: str
    email: str
    role: Literal["user", "admin"]
    disabled: bool
    createdAt: str
    activeTokens: int


class UserStatusUpdate(BaseModel):
    disabled: bool


class ResetPasswordRequest(BaseModel):
    newPassword: str = Field(..., min_length=8, max_length=128)

    @field_validator("newPassword")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"[0-9]", v):
            raise ValueError("密码须同时包含字母和数字")
        return v


class AdminEvent(BaseModel):
    id: int
    at: str
    userId: Optional[int]
    username: str
    type: str
    detail: str


class AdminStats(BaseModel):
    last30Days: dict[str, int]
    generateProviders: dict[str, int]
    generateDaily14d: list[dict]
    topUsers: list[dict]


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


class ResumeDiagnoseRequest(BaseModel):
    resumeData: GeneratedResumeData
    jobDescription: str = Field(..., min_length=20, max_length=12000)
    targetRole: str = ''
    enableLlm: bool = True
    userLlm: UserLlmConfig | None = None


class AtsKeywordSummary(BaseModel):
    matchedKeywords: list[str]
    missingKeywords: list[str]
    coverageRate: float


class AtsRuleCheck(BaseModel):
    code: str
    label: str
    status: Literal['pass', 'warn', 'fail']
    detail: str


class JdEvidenceItem(BaseModel):
    jdRequirement: str
    matchedQuote: str
    section: str
    matchLevel: Literal['strong', 'partial', 'missing']
    gapAdvice: str


class DiagnoseMeta(BaseModel):
    provider: Literal['llm', 'rule-only']
    fallbackReason: str
    latencyMs: int


class ResumeDiagnoseResponse(BaseModel):
    atsScore: int = Field(..., ge=0, le=100)
    keywordSummary: AtsKeywordSummary
    ruleChecks: list[AtsRuleCheck]
    evidenceMappings: list[JdEvidenceItem]
    overallAdvice: str
    meta: DiagnoseMeta


class ResumeTailorRequest(BaseModel):
    resumeData: GeneratedResumeData
    jobDescription: str = Field(..., min_length=20, max_length=12000)
    focusSections: list[Literal['summary', 'workExperience', 'projects', 'skills']] = [
        'summary', 'workExperience', 'projects', 'skills']
    missingKeywords: list[str] = []
    enableRag: bool = True
    userLlm: UserLlmConfig | None = None


class ResumeDiffItem(BaseModel):
    id: str
    section: Literal['summary', 'workExperience', 'projects', 'skills']
    itemId: int | None = None
    field: str
    label: str
    before: str
    after: str
    reason: str
    factCheckStatus: Literal['verified', 'needs_confirmation']
    warnings: list[str]


class TailorMeta(BaseModel):
    provider: Literal['llm', 'local-fallback']
    fallbackReason: str
    knowledgeHits: list[KnowledgeHit]
    latencyMs: int


class ResumeTailorResponse(BaseModel):
    diffs: list[ResumeDiffItem]
    meta: TailorMeta


class InterviewCreateRequest(BaseModel):
    title: str = ''
    jobDescription: str = Field(..., min_length=10, max_length=12000)
    resumeData: GeneratedResumeData | None = None
    focusExperience: str = ''
    style: Literal['gentle', 'technical', 'stress', 'hr'] = 'technical'
    maxQuestions: int = Field(default=5, ge=3, le=10)
    enableRag: bool = True
    userLlm: UserLlmConfig | None = None

    @model_validator(mode='after')
    def require_material(self):
        if not self.resumeData and not self.focusExperience.strip():
            raise ValueError('请选择简历或填写经历')
        return self


class InterviewTurnRequest(BaseModel):
    answer: str = Field(..., min_length=1, max_length=8000, pattern=r'\S')
    userLlm: UserLlmConfig | None = None


class InterviewFinishRequest(BaseModel):
    userLlm: UserLlmConfig | None = None


class InterviewTopicPlan(BaseModel):
    topic: str
    question: str = Field(..., min_length=1)


class InterviewTurn(BaseModel):
    id: str
    role: Literal['assistant', 'user']
    content: str
    topicIndex: int
    followUpDepth: int
    action: Literal['follow_up', 'next_topic', 'wrap_up', 'answer']


class RubricDimensionScore(BaseModel):
    key: Literal['technical_depth', 'project_authenticity', 'star_clarity', 'jd_alignment', 'adaptability']
    name: str
    score: int = Field(..., ge=1, le=5)
    comment: str


class InterviewTurnReview(BaseModel):
    question: str
    answerSummary: str
    score: int = Field(..., ge=0, le=100)
    improvedAnswerHint: str


class InterviewReport(BaseModel):
    overallScore: int = Field(..., ge=0, le=100)
    recommendation: Literal['strong_hire', 'hire', 'borderline', 'no_hire']
    dimensions: list[RubricDimensionScore] = Field(..., min_length=5, max_length=5)
    strengths: list[str]
    weaknesses: list[str]
    turnReviews: list[InterviewTurnReview]
    resumeFeedbackSuggestions: list[str]
    provider: Literal['llm', 'local-fallback']

    @model_validator(mode='after')
    def unique_dimensions(self):
        if len({d.key for d in self.dimensions}) != 5:
            raise ValueError('评分维度重复')
        return self


class InterviewSessionMeta(BaseModel):
    id: str
    title: str
    style: Literal['gentle', 'technical', 'stress', 'hr']
    status: Literal['in_progress', 'completed']
    currentTopicIndex: int
    maxQuestions: int
    createdAt: str
    updatedAt: str


class InterviewSessionDetail(InterviewSessionMeta):
    plan: list[InterviewTopicPlan]
    turns: list[InterviewTurn]
    knowledgeHits: list[KnowledgeHit]
    report: InterviewReport | None
