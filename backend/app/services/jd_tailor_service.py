import asyncio
import json
import re
from time import perf_counter
from uuid import uuid4

from pydantic import BaseModel, Field

from app.core.config_resolver import resolve_llm_config
from app.core.errors import AppError
from app.core.llm_gateway import get_llm_gateway
from app.core.prompt_registry import prompts
from app.models.schemas import (JdEvidenceItem, KnowledgeHit, ResumeDiagnoseResponse,
                                ResumeDiffItem, ResumeTailorResponse)
from app.services import ats_engine, knowledge_base


class Evidence(BaseModel):
    evidenceMappings: list[JdEvidenceItem] = Field(min_length=1)
    overallAdvice: str


class Edit(BaseModel):
    section: str
    itemId: int | None = None
    after: str = Field(min_length=1)
    reason: str


class Draft(BaseModel):
    diffs: list[Edit]


async def structured(name, schema, data, user_llm):
    prompt = prompts.get(name).render(schema=json.dumps(schema.model_json_schema(), ensure_ascii=False))
    messages = [dict(role='system', content=prompt),
                dict(role='user', content=json.dumps(data, ensure_ascii=False))]
    result = await get_llm_gateway().complete_json(
        messages, user_llm, response_format={'type': 'json_object'},
    )
    return schema.model_validate(result)


async def retrieve(jd, enabled):
    if not enabled:
        return []
    refs = await asyncio.to_thread(knowledge_base.retrieve_context, jd)
    return [KnowledgeHit(**r, snippet=r['content'][:160]) for r in refs]


async def diagnose(req):
    start = perf_counter()
    score, summary, checks, evidence = ats_engine.analyze(req.resumeData, req.jobDescription)
    advice = '优先补充真实项目中使用过的缺失技能与可核实的数据。'
    reason = '模型已关闭' if not req.enableLlm else '未配置模型'
    if req.enableLlm and resolve_llm_config(req.userLlm).ready:
        try:
            result = await structured('diagnose', Evidence, req.model_dump(exclude={'userLlm'}), req.userLlm)
            # 只忽略排版空白，引用仍须来自同一分区的单个字段。
            fields = [(section, re.sub(r'\s+', '', value))
                      for section, value in ats_engine.sections(req.resumeData)]
            for row in result.evidenceMappings:
                if row.matchLevel == 'missing':
                    row.matchedQuote = ''
                    continue
                quote = re.sub(r'\s+', '', row.matchedQuote)
                if not quote or not any(section == row.section and quote in value for section, value in fields):
                    raise ValueError('引用未匹配')
            evidence, advice, reason = result.evidenceMappings, result.overallAdvice, ''
        except (AppError, ValueError):
            reason = '模型调用失败或引用无法核实'
    return ResumeDiagnoseResponse(atsScore=score, keywordSummary=summary, ruleChecks=checks,
        evidenceMappings=evidence, overallAdvice=advice, meta=dict(provider='rule-only' if reason else 'llm',
        fallbackReason=reason, latencyMs=int((perf_counter() - start) * 1000)))


def editable(resume):
    yield 'summary', None, '个人简介', resume.summary
    yield 'skills', None, '技能', '\n'.join(s.skillName for s in resume.skills)
    for item in resume.projects:
        yield 'projects', item.id, '项目经历 · ' + item.projectName, item.description
    for item in resume.workExperience:
        yield 'workExperience', item.id, '工作经历 · ' + item.company, item.description


def normalize(req, draft, fields):
    diffs = []
    seen = set()
    for edit in draft.diffs:
        key = edit.section, edit.itemId
        if key not in fields or key in seen:
            continue
        label, before = fields[key]
        after = edit.after.strip()
        if not after or after == before:
            continue
        seen.add(key)
        status, warnings = ats_engine.check_fact_grounding(req.resumeData, before, after)
        diffs.append(ResumeDiffItem(id=uuid4().hex, section=edit.section, itemId=edit.itemId,
            field='description' if edit.itemId is not None else edit.section, label=label,
            before=before, after=after, reason=edit.reason, factCheckStatus=status, warnings=warnings))
    return diffs


async def tailor(req):
    start = perf_counter()
    hits = await retrieve(req.jobDescription, req.enableRag)
    fields = {(s, i): (label, text) for s, i, label, text in editable(req.resumeData) if s in req.focusSections}
    reason = '未配置模型'
    if resolve_llm_config(req.userLlm).ready:
        try:
            data = req.model_dump(exclude={'userLlm'})
            data['references'] = [h.model_dump() for h in hits]
            draft = await structured('tailor', Draft, data, req.userLlm)
            data['draft'] = draft.model_dump()
            checked = await structured('fact_check', Draft, data, req.userLlm)
            diffs = normalize(req, checked, fields)
            reason = ''
        except (AppError, ValueError):
            reason = '模型调用或事实核查失败'
    if reason:
        missing = req.missingKeywords or ats_engine.analyze(req.resumeData, req.jobDescription)[1].missingKeywords
        focus = '、'.join(missing[:4]) or '岗位核心要求'
        edits = [Edit(section=s, itemId=i, after=f'{text}\n【请补充与{focus}相关的真实成果】'.strip(),
                      reason='本地填写模板，请按实际经历替换方括号内容')
                 for (s, i), (_, text) in fields.items()]
        diffs = normalize(req, Draft(diffs=edits), fields)
        for item in diffs:
            item.factCheckStatus = 'needs_confirmation'
            item.warnings.append('待填写模板')
    return ResumeTailorResponse(diffs=diffs, meta=dict(provider='local-fallback' if reason else 'llm',
        fallbackReason=reason, knowledgeHits=hits, latencyMs=int((perf_counter() - start) * 1000)))
