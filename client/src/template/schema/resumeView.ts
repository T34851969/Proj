import type {
  Education,
  Honor,
  PersonalInfo,
  Project,
  SectionKey,
  Skill,
  WorkExperience,
} from '../../types/resume';
import { normalizeSectionOrder } from '../../constants/sectionOrder';

/** SchemaRenderer 需要的简历数据切片(store 状态或外部样例数据均可) */
export interface ResumeView {
  personalInfo: PersonalInfo;
  education: Education[];
  workExperience: WorkExperience[];
  skills: Skill[];
  projects: Project[];
  honors: Honor[];
  summary: string;
  sectionOrder: SectionKey[];
}

const EMPTY_INFO: PersonalInfo = {
  name: '', gender: '', phone: '', email: '', university: '', politicalStatus: '',
  website: '', avatar: '', major: '', applicationPosition: '', age: '',
};

const list = <T>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : []);

/** 宽松读取:导入的旧数据/样例 JSON 可能缺字段,一律补空,渲染不崩 */
export function toResumeView(source: unknown): ResumeView {
  const s = (source && typeof source === 'object' ? source : {}) as Record<string, unknown>;
  const info = (s.personalInfo && typeof s.personalInfo === 'object' ? s.personalInfo : {}) as Partial<PersonalInfo>;
  return {
    personalInfo: { ...EMPTY_INFO, ...info },
    education: list<Education>(s.education),
    workExperience: list<WorkExperience>(s.workExperience),
    skills: list<Skill>(s.skills),
    projects: list<Project>(s.projects),
    honors: list<Honor>(s.honors),
    summary: typeof s.summary === 'string' ? s.summary : '',
    sectionOrder: normalizeSectionOrder(s.sectionOrder as SectionKey[] | undefined),
  };
}
