from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field
from .common import UserLlmConfig
from .kb import KnowledgeHit
from .resume import GeneratedResumeData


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
