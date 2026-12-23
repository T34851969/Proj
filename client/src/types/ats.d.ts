import type { GeneratedResumeData, KnowledgeHit } from './agent'
export interface UserLlmConfig { apiUrl: string; apiKey: string; model: string }

export interface ResumeDiagnoseRequest {
  resumeData: GeneratedResumeData;
  jobDescription: string;
  targetRole?: string;
  enableLlm?: boolean;
  userLlm?: UserLlmConfig | null;
}
export interface AtsKeywordSummary {
  matchedKeywords: (string)[];
  missingKeywords: (string)[];
  coverageRate: number;
}
export interface AtsRuleCheck {
  code: string;
  label: string;
  status: 'pass' | 'warn' | 'fail';
  detail: string;
}
export interface JdEvidenceItem {
  jdRequirement: string;
  matchedQuote: string;
  section: string;
  matchLevel: 'strong' | 'partial' | 'missing';
  gapAdvice: string;
}
export interface DiagnoseMeta {
  provider: 'llm' | 'rule-only';
  fallbackReason: string;
  latencyMs: number;
}
export interface ResumeDiagnoseResponse {
  atsScore: number;
  keywordSummary: AtsKeywordSummary;
  ruleChecks: (AtsRuleCheck)[];
  evidenceMappings: (JdEvidenceItem)[];
  overallAdvice: string;
  meta: DiagnoseMeta;
}
export interface ResumeTailorRequest {
  resumeData: GeneratedResumeData;
  jobDescription: string;
  focusSections?: ('summary' | 'workExperience' | 'projects' | 'skills')[];
  missingKeywords?: (string)[];
  enableRag?: boolean;
  userLlm?: UserLlmConfig | null;
}
export interface ResumeDiffItem {
  id: string;
  section: 'summary' | 'workExperience' | 'projects' | 'skills';
  itemId: number | null;
  field: string;
  label: string;
  before: string;
  after: string;
  reason: string;
  factCheckStatus: 'verified' | 'needs_confirmation';
  warnings: (string)[];
}
export interface TailorMeta {
  provider: 'llm' | 'local-fallback';
  fallbackReason: string;
  knowledgeHits: (KnowledgeHit)[];
  latencyMs: number;
}
export interface ResumeTailorResponse {
  diffs: (ResumeDiffItem)[];
  meta: TailorMeta;
}
