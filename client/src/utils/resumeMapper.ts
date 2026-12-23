import type { ResumeState } from '../types/resume'
import type { GeneratedResumeData, ResumeGenerateRequest } from '../types/agent'

export function resumeDataFromStore(store: GeneratedResumeData): GeneratedResumeData {
  const { personalInfo, education, skills, projects, workExperience, honors, summary } = store
  return { personalInfo, education, skills, projects, workExperience, honors, summary }
}

export function applyGeneratedResumeData(generated: GeneratedResumeData) {
  const snapshot = JSON.parse(JSON.stringify(resumeDataFromStore(generated))) as GeneratedResumeData
  return { ...snapshot, currentId: nextIdFromGeneratedResume(snapshot) }
}

export function nextIdFromGeneratedResume(resumeData: GeneratedResumeData) {
  const allIds = [
    ...resumeData.education.map(item => item.id),
    ...resumeData.workExperience.map(item => item.id),
    ...resumeData.skills.map(item => item.id),
    ...resumeData.projects.map(item => item.id),
    ...resumeData.honors.map(item => item.id)
  ].filter((id) => typeof id === 'number' && !Number.isNaN(id));

  return allIds.length > 0 ? Math.max(...allIds) + 1 : 1;
}

export function buildGenerateRequestFromStore(resumeStore: ResumeState): ResumeGenerateRequest {
  const info = resumeStore.personalInfo;
  return {
    name: info.name,
    gender: info.gender,
    age: info.age,
    phone: info.phone,
    email: info.email,
    website: info.website,
    school: info.university,
    major: info.major,
    degree: resumeStore.education[0]?.degree || "",
    politicalStatus: info.politicalStatus,
    applicationPosition: info.applicationPosition,
    targetRole: resumeStore.agentConfig.targetRole || info.applicationPosition,
    targetIndustry: resumeStore.agentConfig.targetIndustry,
    ranking: resumeStore.agentConfig.ranking,
    courses: resumeStore.agentConfig.courses,
    skillsText: resumeStore.skills.map((item) => item.skillName).filter(Boolean).join("\n"),
    honorsText: resumeStore.honors.map((item) => item.honorName).filter(Boolean).join("\n"),
    interests: resumeStore.agentConfig.interests,
    selfIntroduction: resumeStore.summary,
    templateId: resumeStore.agentConfig.templateId,
    enableRag: resumeStore.agentConfig.enableRag,
    wordCount: resumeStore.agentConfig.wordCount,
    educationExperiences: resumeStore.education.map((item) => ({
      school: item.school,
      degree: item.degree,
      major: item.major,
      startDate: item.startDate,
      endDate: item.endDate
    })),
    workExperiences: resumeStore.workExperience.map((item) => ({
      company: item.company,
      position: item.position,
      startDate: item.startDate || "",
      endDate: item.endDate || "",
      description: item.description
    })),
    projectExperiences: resumeStore.projects.map((item) => ({
      projectName: item.projectName,
      role: item.role,
      startDate: item.startDate,
      endDate: item.endDate,
      briefIntroduction: item.briefIntroduction,
      description: item.description
    }))
  };
}
