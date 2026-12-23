from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, model_validator
from .common import UserLlmConfig
from .kb import KnowledgeHit
from .resume import GeneratedResumeData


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
