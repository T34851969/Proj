from __future__ import annotations

from typing import Any, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator
from .common import UserLlmConfig, _none_to_empty
from .kb import KnowledgeHit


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


class GeneratedResumeMeta(BaseModel):
    provider: Literal["llm", "local-fallback"]
    templateId: str
    templateName: str
    knowledgeHits: List[KnowledgeHit] = []
    fallbackReason: str = ""


class GeneratedResumeResponse(BaseModel):
    resumeData: GeneratedResumeData
    meta: GeneratedResumeMeta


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
