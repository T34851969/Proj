"""Deterministic ATS scoring and fact checks over visible resume text."""
import re

from app.models.schemas import AtsKeywordSummary, AtsRuleCheck, GeneratedResumeData, JdEvidenceItem

TERMS = ('沟通能力 团队协作 项目管理 数据分析 系统设计 性能优化 嵌入式 单片机 机器学习 深度学习 '
         '大模型 自然语言处理 分布式 微服务 高并发 数据库 需求分析 自动化测试 产品设计 操作系统 '
         '计算机网络 多线程 实时系统 数据结构 算法 云计算 人工智能 电路设计 硬件调试').split()
TOKEN = re.compile(r'(?<![\w.])(?:\.NET|[a-z][a-z\d]*(?:[.-][a-z\d]+)*(?:\+\+|#)?)', re.I | re.ASCII)
NUMBER = re.compile(r'\d+(?:\.\d+)?(?:[%％万亿千倍年]|ms|秒|毫秒|GB|MB|QPS)?', re.I)
STOP = set('a an and the of for in on or to is with experience years using we are you'.split())


def keywords(text):
    words = [w for w in TOKEN.findall(text) if w.lower() not in STOP]
    words.extend(w for w in TERMS if w in text)
    return {w.lower(): w for w in words}


def sections(resume):
    for section, items in resume.model_dump(exclude={'personalInfo'}).items():
        if isinstance(items, str):
            yield section, items
        else:
            for item in items:
                for value in item.values():
                    if isinstance(value, str) and value:
                        yield section, value


def check_fact_grounding(source_resume: GeneratedResumeData, before: str, after: str) -> tuple[str, list[str]]:
    source = '\n'.join([before, *(v for _, v in sections(source_resume))])
    known = keywords(source)
    numbers = {n.lower() for n in NUMBER.findall(source)}
    warnings = [n for n in NUMBER.findall(after) if n.lower() not in numbers]
    warnings.extend(w for k, w in keywords(after).items() if k not in known)
    return ('needs_confirmation' if warnings else 'verified', list(dict.fromkeys(warnings)))


def analyze(resume, jd):
    fields = list(sections(resume))
    evidence = []
    index = {}
    for section, value in fields:
        for key in keywords(value):
            index.setdefault(key, (section, value))
    matched, missing = [], []
    for key, term in keywords(jd).items():
        section, quote = index.get(key, ('', ''))
        (matched if quote else missing).append(term)
        evidence.append(JdEvidenceItem(jdRequirement=term, matchedQuote=quote, section=section,
                                       matchLevel='partial' if quote else 'missing',
                                       gapAdvice='' if quote else '如有相关经验，请补充实例'))
    coverage = len(matched) / max(1, len(evidence))
    items = [*resume.projects, *resume.workExperience]
    descriptions = [i.description for i in items] or [resume.summary]
    density = sum(bool(NUMBER.search(d)) for d in descriptions) / len(descriptions)
    complete = sum(map(bool, (resume.personalInfo.name, resume.education, items,
                              resume.skills, resume.summary))) / 5
    concise = sum(1 <= len(d.strip()) <= 300 for d in descriptions) / len(descriptions)
    checks = [AtsRuleCheck(code=code, label=label, status='pass' if ratio == 1 else
                           'warn' if ratio else 'fail', detail=f'{label}达标率 {ratio:.0%}')
              for code, label, ratio in [('coverage', '关键词覆盖', coverage), ('metrics', '量化表达', density),
                                         ('sections', '分区完整', complete), ('length', '描述长度（1–300 字）', concise)]]
    score = round(50 * coverage + 20 * density + 15 * complete + 15 * concise)
    return score, AtsKeywordSummary(matchedKeywords=matched, missingKeywords=missing,
                                    coverageRate=coverage), checks, evidence
