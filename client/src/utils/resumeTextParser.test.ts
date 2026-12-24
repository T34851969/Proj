import { describe, expect, it } from 'vitest'
import { parseResumeText } from './resumeTextParser'

describe('parseResumeText', () => {
  it('recognizes common Chinese and English section titles and maps seven sections', () => {
    const result = parseResumeText(`个人联系方式\n姓名：林同学 | 邮箱：lin@example.com | 手机：13800138000\n\n教育背景\n2022.09-2026.06 某某大学\n专业：软件工程 本科\n\n实习经验\n2025.06-2025.09 示例科技\n岗位：后端实习生\n负责订单接口开发。\n\nProjects\n项目：校园服务平台 | 角色：负责人\n将接口响应时间降低 20%。\n\nTechnical Skills\nPython\nFastAPI\n\nAwards\n校级一等奖学金\n\nAbout Me\n关注后端工程与服务稳定性。`)

    expect(result.detected).toEqual(['personalInfo', 'education', 'workExperience', 'projects', 'skills', 'honors', 'summary'])
    expect(result.personalInfo).toMatchObject({ name: '林同学', email: 'lin@example.com', phone: '13800138000' })
    expect(result.education[0]).toMatchObject({ school: '2022.09-2026.06 某某大学', startDate: '2022-09', endDate: '2026-06' })
    expect(result.workExperience[0]).toMatchObject({ company: '示例科技', position: '后端实习生', startDate: '2025-06', endDate: '2025-09' })
    expect(result.projects[0].description).toContain('响应时间降低 20%')
    expect(result.claimCandidates).toContain('负责订单接口开发。')
    expect(result.claimCandidates).toContain('将接口响应时间降低 20%。')
    expect(result.skills.map(item => item.skillName)).toEqual(['Python', 'FastAPI'])
    expect(result.summary).toContain('服务稳定性')
  })

  it('does not mark empty sections as detected and explains missing headings', () => {
    const result = parseResumeText('姓名：王同学\n邮箱：wang@example.com')
    expect(result.detected).toEqual(['personalInfo'])
    expect(result.warnings.join(' ')).toContain('未识别到标准分区标题')
    expect(result.warnings.join(' ')).toContain('未识别的分区不会覆盖现有简历')
  })

  it('marks heuristic name and experience-title guesses for confirmation', () => {
    const result = parseResumeText(`个人信息\n林同学\n\n工作经历\n2024.06-2024.09 示例科技\n负责接口开发和联调。\n\n项目经历\n2024.01-2024.05 校园系统\n参与需求分析和开发。`)
    expect(result.reviewFlags.map(flag => flag.section)).toEqual(['personalInfo', 'workExperience', 'projects'])
    expect(result.reviewFlags[0].message).toContain('姓名')
  })

  it('returns a useful warning for unrelated input', () => {
    const result = parseResumeText('这是一段没有简历字段的普通介绍文本。')
    expect(result.detected).toEqual([])
    expect(result.warnings.join(' ')).toContain('没有识别出可导入内容')
  })
})
