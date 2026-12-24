import type { Education, Honor, PersonalInfo, Project, Skill, WorkExperience } from '../types/resume'

export type ResumeSectionKey = 'personalInfo' | 'education' | 'workExperience' | 'projects' | 'skills' | 'honors' | 'summary'
export interface ParsedResumeText {
  personalInfo: Partial<PersonalInfo>
  education: Omit<Education, 'id'>[]
  workExperience: Omit<WorkExperience, 'id'>[]
  projects: Omit<Project, 'id'>[]
  skills: Omit<Skill, 'id'>[]
  honors: Omit<Honor, 'id'>[]
  summary: string
  detected: ResumeSectionKey[]
  claimCandidates: string[]
  reviewFlags: Array<{ section: ResumeSectionKey; message: string }>
  warnings: string[]
}

const SECTION_TITLES: Record<ResumeSectionKey, string[]> = {
  personalInfo: ['个人信息', '基本信息', '个人资料', '联系方式', '个人联系方式', '求职意向', '个人概况', '个人简介', 'Personal Information', 'Contact Information', 'Profile'],
  education: ['教育经历', '教育背景', '教育情况', '学习经历', '学历背景', '教育信息', 'Education', 'Education Background'],
  workExperience: ['工作经历', '工作经验', '实习经历', '工作与实习', '实习经验', '职业经历', '任职经历', '实践经历', 'Work Experience', 'Employment'],
  projects: ['项目经历', '项目经验', '项目实践', '项目作品', '个人项目', '科研项目', '课题经历', 'Project Experience', 'Projects'],
  skills: ['专业技能', '技能特长', '技能清单', '技术技能', '技术栈', '掌握技能', '个人技能', 'Skills', 'Technical Skills'],
  honors: ['荣誉奖项', '获奖经历', '奖项荣誉', '证书奖项', '资格证书', '证书与奖项', 'Awards', 'Honors', 'Certificates'],
  summary: ['自我评价', '个人总结', '自我介绍', '个人优势', '职业简介', '个人陈述', '求职总结', 'Summary', 'About Me', 'Objective'],
}

const normalizeHeading = (line: string) => line
  .replace(/^\s{0,3}#{1,6}\s*/, '')
  .replace(/^\s*(?:第?[一二三四五六七八九十\d]+[章节部分、.．)）]\s*)/, '')
  .replace(/[：:：\s|｜·•—-]+$/g, '')
  .replace(/[\s()（）【】\[\]{}]/g, '')
  .toLocaleLowerCase()

const titleLookup = new Map<string, ResumeSectionKey>()
for (const [section, titles] of Object.entries(SECTION_TITLES) as [ResumeSectionKey, string[]][]) {
  for (const title of titles) titleLookup.set(normalizeHeading(title), section)
}

function sectionHeading(line: string): ResumeSectionKey | undefined {
  const normalized = normalizeHeading(line)
  if (!normalized || normalized.length > 24) return undefined
  return titleLookup.get(normalized)
}

function cleanLines(value: string): string[] {
  const normalized = value
    .replace(/\r\n?/g, '\n')
    .replace(/[\u00a0\u3000]/g, ' ')
    .replace(/[ \t]+/g, ' ')
  const merged: string[] = []
  let activeSection: ResumeSectionKey = 'personalInfo'
  for (const raw of normalized.split('\n')) {
    const line = raw.trim().replace(/^\s*(?:[-*•●▪▫‣]\s*|\d{1,2}[.)、]\s+)/, '')
    if (!line) {
      if (merged.length && merged[merged.length - 1] !== '') merged.push('')
      continue
    }
    const heading = sectionHeading(line)
    if (heading) {
      activeSection = heading
      merged.push(line)
      continue
    }
    const previous = merged[merged.length - 1]
    // PDF text extraction often wraps a single sentence onto a second line.
    const isFieldLine = /^(?:姓名|名字|联系电话|手机号码|手机号|电话|电子邮箱|邮箱|学校|院校|专业|年龄|性别|政治面貌|求职意向|应聘岗位|目标岗位|申请职位|期望职位|个人主页|个人网站|博客|GitHub|项目名称|项目)\s*[：:]/i.test(line)
    const previousIsField = previous ? /^(?:姓名|名字|联系电话|手机号码|手机号|电话|电子邮箱|邮箱|学校|院校|专业|年龄|性别|政治面貌|求职意向|应聘岗位|目标岗位|申请职位|期望职位|个人主页|个人网站|博客|GitHub|项目名称|项目)\s*[：:]/i.test(previous) : false
    const hasResumeDate = (value: string) => /(?:19|20)\d{2}\s*(?:年\s*)?(?:[.\-/至~—–]|年\s*至\s*)/.test(value)
    const startsDescription = /^(?:负责|参与|主导|协助|完成|设计|开发|实现|优化|搭建|推动|组织|维护|将|结果|成果|亮点|Responsibilit|Implemented|Developed)/i.test(line)
    if (activeSection !== 'skills' && activeSection !== 'honors' && previous && previous !== '' && !sectionHeading(previous) && !sectionHeading(line) && !isFieldLine && !previousIsField && !startsDescription && !hasResumeDate(previous) && !/^[-*•●▪▫‣]/.test(raw.trim()) && !/[。！？.!?；;：:]$/.test(previous) && !/^(?:19|20)\d{2}/.test(line)) {
      merged[merged.length - 1] = `${previous} ${line}`
    } else merged.push(line)
  }
  return merged.filter((line, index, rows) => line !== '' || rows[index - 1] !== '')
}

function splitSections(lines: string[]) {
  const buckets = new Map<ResumeSectionKey, string[]>()
  let active: ResumeSectionKey = 'personalInfo'
  let sawHeading = false
  for (const line of lines) {
    const heading = sectionHeading(line)
    if (heading) {
      active = heading
      sawHeading = true
      if (!buckets.has(active)) buckets.set(active, [])
      continue
    }
    if (!buckets.has(active)) buckets.set(active, [])
    buckets.get(active)!.push(line)
  }
  return { buckets, sawHeading }
}

const labelPatterns: Array<[keyof PersonalInfo, RegExp]> = [
  ['name', /(?:姓名|名字|Name)\s*[：:]\s*([^|｜,，;；]+)/i],
  ['phone', /(?:联系电话|手机号码|手机号|电话|Mobile|Phone)\s*[：:]\s*([+\d()\-\s]{7,})/i],
  ['email', /(?:电子邮箱|邮箱|Email|E-mail)\s*[：:]\s*([\w.+-]+@[\w.-]+\.[A-Za-z]{2,})/i],
  ['university', /(?:毕业院校|学校|院校|University|School)\s*[：:]\s*([^|｜,，;；]+)/i],
  ['major', /(?:专业|Major)\s*[：:]\s*([^|｜,，;；]+)/i],
  ['age', /(?:年龄|Age)\s*[：:]\s*(\d{1,2})/i],
  ['gender', /(?:性别|Gender)\s*[：:]\s*(男|女|其他|Male|Female)/i],
  ['politicalStatus', /(?:政治面貌)\s*[：:]\s*([^|｜,，;；]+)/i],
  ['applicationPosition', /(?:求职意向|应聘岗位|目标岗位|申请职位|期望职位|求职岗位)\s*[：:]\s*([^|｜,，;；]+)/i],
  ['website', /(?:个人主页|个人网站|博客|GitHub|主页|Website)\s*[：:]\s*(https?:\/\/\S+|www\.\S+)/i],
]

function personalInfo(lines: string[]): Partial<PersonalInfo> {
  const joined = lines.join('\n')
  const output: Partial<PersonalInfo> = {}
  for (const [key, pattern] of labelPatterns) {
    const match = joined.match(pattern)
    if (match?.[1]) output[key] = match[1].trim().replace(/[|｜,，;；]+$/, '') as never
  }
  if (!output.name) {
    const candidate = lines.find(line => line.length <= 16 && !/[:：@\d]/.test(line) && !sectionHeading(line))
    if (candidate) output.name = candidate.replace(/\s+(?:男|女)$/, '')
  }
  const inlineEmail = joined.match(/[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/)
  if (!output.email && inlineEmail) output.email = inlineEmail[0]
  const inlinePhone = joined.match(/(?:\+?86[-\s]?)?1[3-9]\d{9}/)
  if (!output.phone && inlinePhone) output.phone = inlinePhone[0]
  return output
}

const DATE_RANGE = /(?:19|20)\d{2}(?:[.\-/年]\d{1,2})?\s*(?:至|到|[-~—–])\s*(?:(?:19|20)\d{2}(?:[.\-/年]\d{1,2})?|至今|现在|Present)/i
const dateParts = (text: string) => {
  const match = text.match(/((?:19|20)\d{2})(?:[.\-/年](\d{1,2}))?\s*(?:至|到|[-~—–])\s*((?:19|20)\d{2})(?:[.\-/年](\d{1,2}))?|((?:19|20)\d{2})(?:[.\-/年](\d{1,2}))?\s*(?:至今|现在|present)/i)
  if (!match) return { startDate: '', endDate: '' }
  const startDate = `${match[1]}${match[2] ? `-${match[2].padStart(2, '0')}` : ''}`
  const endDate = match[3] ? `${match[3]}${match[4] ? `-${match[4].padStart(2, '0')}` : ''}` : '至今'
  return { startDate, endDate }
}

function entryBlocks(lines: string[]) {
  const blocks: string[][] = []
  for (const line of lines) {
    if (!line) { if (blocks.length && blocks[blocks.length - 1].length) blocks.push([]); continue }
    const current = blocks[blocks.length - 1]
    const startsEntry = DATE_RANGE.test(line) || /^(?:公司|单位|学校|项目名称|项目|Company)\s*[：:]/i.test(line)
    if (!current || (startsEntry && current.length > 0)) blocks.push([line])
    else current.push(line)
  }
  return blocks.filter(block => block.length)
}

function labeled(text: string, label: RegExp) { return text.match(label)?.[1]?.trim() ?? '' }

function parseEducation(lines: string[]): Omit<Education, 'id'>[] {
  return entryBlocks(lines).map(block => {
    const text = block.join(' ')
    const dates = dateParts(text)
    const school = labeled(text, /(?:学校|院校|大学|学院)\s*[：:]\s*([^，,;；|｜]+)/i) || block.find(line => /大学|学院|学校/.test(line)) || ''
    const major = labeled(text, /(?:专业|Major)\s*[：:]\s*([^，,;；|｜]+)/i)
    const degree = labeled(text, /(?:学历|学位|Degree)\s*[：:]\s*([^，,;；|｜]+)/i) || (text.match(/博士|硕士|本科|专科|研究生|PhD|Bachelor|Master/i)?.[0] ?? '')
    const inferredMajor = major || block.find(line => line !== school && line !== degree && !DATE_RANGE.test(line) && /专业|工程|科学|管理|文学|学/.test(line)) || ''
    return { school: school.replace(/^(?:学校|院校)[：:]/, '').trim(), degree, major: inferredMajor, ...dates }
  }).filter(item => Object.values(item).some(Boolean))
}

function parseExperiences(lines: string[], kind: 'work'): Omit<WorkExperience, 'id'>[]
function parseExperiences(lines: string[], kind: 'project'): Omit<Project, 'id'>[]
function parseExperiences(lines: string[], kind: 'work' | 'project'): (Omit<WorkExperience, 'id'> | Omit<Project, 'id'>)[] {
  return entryBlocks(lines).map(block => {
    const text = block.join('\n')
    const dates = dateParts(text)
    const company = labeled(text, /(?:公司|单位|组织|Company)\s*[：:]\s*([^\n，,;；|｜]+)/i)
    const position = labeled(text, /(?:职位|岗位|职务|角色|Role|Position)\s*[：:]\s*([^\n，,;；|｜]+)/i)
    const projectName = labeled(text, /(?:项目名称|项目|Project)\s*[：:]\s*([^\n，,;；|｜]+)/i)
    const header = block[0].replace(DATE_RANGE, '').replace(/[|｜]/g, ' ').trim()
    const description = block.slice(1).join('\n').trim()
    if (kind === 'work') return {
      company: company || header,
      position,
      ...dates,
      description: description || block.slice(company || position ? 0 : 1).join('\n').trim(),
    }
    const briefIntroduction = labeled(text, /(?:项目简介|简介|概述)\s*[：:]\s*([^\n]+)/i)
    return {
      projectName: projectName || header,
      role: position,
      ...dates,
      briefIntroduction,
      description: description || block.slice(projectName || position ? 0 : 1).join('\n').trim(),
    }
  }).filter(item => Object.values(item).some(Boolean))
}

export function parseResumeText(input: string): ParsedResumeText {
  const lines = cleanLines(input)
  const { buckets, sawHeading } = splitSections(lines)
  const get = (key: ResumeSectionKey) => buckets.get(key) ?? []
  const info = personalInfo(get('personalInfo'))
  const education = parseEducation(get('education'))
  const workExperience = parseExperiences(get('workExperience'), 'work')
  const projects = parseExperiences(get('projects'), 'project')
  const skills = get('skills').filter(Boolean).map(skillName => ({ skillName }))
  const honors = get('honors').filter(Boolean).map(honorName => ({ honorName, date: dateParts(honorName).startDate, description: '' }))
  const summary = get('summary').filter(Boolean).join('\n')
  const reviewFlags: ParsedResumeText['reviewFlags'] = []
  if (info.name && !get('personalInfo').some(line => /(?:姓名|名字|Name)\s*[：:]/i.test(line))) {
    reviewFlags.push({ section: 'personalInfo', message: '姓名由未标注字段推测，请确认是姓名而非标题或其他文字。' })
  }
  if (education.some(item => item.school && !get('education').some(line => /(?:学校|院校|大学|学院)\s*[：:]/i.test(line)))) {
    reviewFlags.push({ section: 'education', message: '学校名称由经历行推测，请核对学校、学位和日期。' })
  }
  if (workExperience.some(item => item.company && !get('workExperience').some(line => /(?:公司|单位|组织|Company)\s*[：:]/i.test(line)))) {
    reviewFlags.push({ section: 'workExperience', message: '单位名称由经历标题推测，请核对公司、职位和日期。' })
  }
  if (projects.some(item => item.projectName && !get('projects').some(line => /(?:项目名称|项目|Project)\s*[：:]/i.test(line)))) {
    reviewFlags.push({ section: 'projects', message: '项目名称由经历标题推测，请核对项目名称和角色。' })
  }
  const claimPattern = /负责|主导|参与|设计|开发|实现|优化|搭建|推动|提升|降低|增长|减少|缩短|提高|完成|解决|交付|\d+(?:\.\d+)?\s*(?:%|％|倍|ms|秒|万|GB|MB)/i
  const claimCandidates = [...workExperience, ...projects]
    .flatMap(item => item.description.split('\n').map(line => line.trim()))
    .filter((line, index, rows) => line.length >= 8 && claimPattern.test(line) && rows.indexOf(line) === index)
  const detected: ResumeSectionKey[] = []
  if (Object.keys(info).length) detected.push('personalInfo')
  if (education.length) detected.push('education')
  if (workExperience.length) detected.push('workExperience')
  if (projects.length) detected.push('projects')
  if (skills.length) detected.push('skills')
  if (honors.length) detected.push('honors')
  if (summary) detected.push('summary')
  const warnings: string[] = []
  if (!sawHeading) warnings.push('未识别到标准分区标题，已按个人信息提取方式尝试解析。')
  if (!detected.length) warnings.push('没有识别出可导入内容，请检查文本是否包含简历分区标题或“姓名：”“邮箱：”等字段。')
  if (detected.length < 7) warnings.push(`当前识别出 ${detected.length}/7 个分区；未识别的分区不会覆盖现有简历。`)
  return { personalInfo: info, education, workExperience, projects, skills, honors, summary, detected, claimCandidates, reviewFlags, warnings }
}
