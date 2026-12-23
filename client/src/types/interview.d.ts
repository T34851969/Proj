import type { GeneratedResumeData, KnowledgeHit } from './agent'
import type { UserLlmConfig } from './ats'

export interface InterviewCreateRequest {
  title?: string;
  jobDescription: string;
  resumeData?: GeneratedResumeData | null;
  focusExperience?: string;
  style?: 'gentle' | 'technical' | 'stress' | 'hr';
  maxQuestions?: number;
  enableRag?: boolean;
  userLlm?: UserLlmConfig | null;
}
export interface InterviewTurnRequest {
  answer: string;
  userLlm?: UserLlmConfig | null;
}
export interface InterviewFinishRequest {
  userLlm?: UserLlmConfig | null;
}
export interface InterviewTopicPlan {
  topic: string;
  question: string;
}
export interface InterviewTurn {
  id: string;
  role: 'assistant' | 'user';
  content: string;
  topicIndex: number;
  followUpDepth: number;
  action: 'follow_up' | 'next_topic' | 'wrap_up' | 'answer';
}
export interface RubricDimensionScore {
  key: 'technical_depth' | 'project_authenticity' | 'star_clarity' | 'jd_alignment' | 'adaptability';
  name: string;
  score: number;
  comment: string;
}
export interface InterviewTurnReview {
  question: string;
  answerSummary: string;
  score: number;
  improvedAnswerHint: string;
}
export interface InterviewReport {
  overallScore: number;
  recommendation: 'strong_hire' | 'hire' | 'borderline' | 'no_hire';
  dimensions: (RubricDimensionScore)[];
  strengths: (string)[];
  weaknesses: (string)[];
  turnReviews: (InterviewTurnReview)[];
  resumeFeedbackSuggestions: (string)[];
  provider: 'llm' | 'local-fallback';
}
export interface InterviewSessionMeta {
  id: string;
  title: string;
  style: 'gentle' | 'technical' | 'stress' | 'hr';
  status: 'in_progress' | 'completed';
  currentTopicIndex: number;
  maxQuestions: number;
  createdAt: string;
  updatedAt: string;
}
export interface InterviewSessionDetail extends InterviewSessionMeta {
  plan: (InterviewTopicPlan)[];
  turns: (InterviewTurn)[];
  knowledgeHits: (KnowledgeHit)[];
  report: InterviewReport | null;
}
