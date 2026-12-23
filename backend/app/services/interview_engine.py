import asyncio
import json
import re
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel

from app.core.config_resolver import resolve_llm_config
from app.core.errors import AppError
from app.core.llm_gateway import get_llm_gateway
from app.models.schemas import (InterviewReport, InterviewSessionDetail, InterviewTopicPlan,
                                InterviewTurn)
from app.services import interview_store as store
from app.services.ats_engine import keywords
from app.services.jd_tailor_service import retrieve, structured


class Plan(BaseModel):
    plan: list[InterviewTopicPlan]


class Evaluation(BaseModel):
    action: Literal['follow_up', 'next_topic', 'wrap_up']
    briefNote: str


QUESTIONS = [
    ('岗位匹配', '结合这段经历，哪项成果最能证明你符合岗位要求？'),
    ('技术取舍', '你比较过哪些方案？最终选择的依据是什么？'),
    ('项目细节', '请复盘一次故障定位，包括验证过程。'),
    ('交付结果', '你如何测量改进前后的效果？'),
    ('团队协作', '遇到意见分歧时，你如何推动决策？'),
    ('可靠性', '如何设计异常处理与回退机制？'),
    ('性能', '如果负载增长十倍，你会先评估哪个瓶颈？'),
    ('质量', '你如何保证测试覆盖关键业务路径？'),
    ('优先级', '工期缩短一半时，你如何调整交付范围？'),
    ('复盘', '如果重新实施，你会改变哪个决定？'),
]
STYLES = {'gentle': '我们从一个例子开始。', 'technical': '请具体到实现细节。',
          'stress': '请直接给出证据。', 'hr': '请突出个人贡献与协作。'}


async def plan_topics(req, material, hits):
    if resolve_llm_config(req.userLlm).ready:
        try:
            data = dict(material=material, maxQuestions=req.maxQuestions,
                        references=[h.snippet for h in hits])
            result = await structured('plan', Plan, data, req.userLlm)
            # 后续按题号访问大纲，题目不足时才需要本地补救。
            if len(result.plan) >= req.maxQuestions:
                return result.plan[:req.maxQuestions]
        except (ValueError, AppError):
            pass
    intro = f'针对「{req.jobDescription[:32]}」，'
    plan = [InterviewTopicPlan(topic=t, question=STYLES[req.style] + (intro if not i else '') + q)
            for i, (t, q) in enumerate(QUESTIONS[:req.maxQuestions])]
    if hits:
        plan[1].question += f'可参考「{hits[0].snippet[:60]}」。'
    return plan


def turn(role, text, index, depth, action):
    return InterviewTurn(id=uuid4().hex, role=role, content=text, topicIndex=index,
                         followUpDepth=depth, action=action)


async def create(req, uid):
    material = req.model_dump_json(exclude={'userLlm': True, 'resumeData': {'personalInfo': {'avatar'}}})
    hits = await retrieve(req.jobDescription, req.enableRag)
    plan = await plan_topics(req, material, hits)
    detail = InterviewSessionDetail(id=uuid4().hex, title=req.title.strip() or req.jobDescription[:32],
        style=req.style, status='in_progress', currentTopicIndex=0, maxQuestions=req.maxQuestions,
        plan=plan, turns=[turn('assistant', plan[0].question, 0, 0, 'next_topic')],
        knowledgeHits=hits, report=None, createdAt=store.now(), updatedAt=store.now())
    return store.save(uid, detail, material)


async def decide_next_action(detail, req):
    prev = detail.turns[-1]
    idx = detail.currentTopicIndex
    follow = len(req.answer.strip()) < 80
    note = ''
    if prev.followUpDepth < 2 and resolve_llm_config(req.userLlm).ready:
        try:
            result = await structured('evaluate', Evaluation, dict(question=prev.content,
                                      answer=req.answer, style=detail.style), req.userLlm)
            follow = result.action == 'follow_up'
            note = result.briefNote
        except (ValueError, AppError):
            pass
    if follow and prev.followUpDepth < 2:
        return dict(action='follow_up', topicIndex=idx, followUpDepth=prev.followUpDepth + 1,
                    briefNote=note or '补充具体证据')
    if idx + 1 < detail.maxQuestions:
        return dict(action='next_topic', topicIndex=idx + 1, followUpDepth=0, briefNote=note or '进入下一题')
    return dict(action='wrap_up', topicIndex=idx, followUpDepth=0, briefNote='大纲已完成')


async def stream_interviewer_reply(detail, material, decision, req):
    if decision['action'] == 'wrap_up':
        yield '面试问题已完成，请点击结束并评分。'
        return
    question = detail.plan[decision['topicIndex']].question
    if decision['action'] == 'follow_up':
        question = STYLES[detail.style] + ('你本人具体做了哪些关键操作？' if decision['followUpDepth'] == 1
                                         else '你用什么指标验证了结果？')
    if resolve_llm_config(req.userLlm).ready:
        emitted = False
        try:
            system = (
                f'你是面试官，风格为 {detail.style}。{STYLES[detail.style]}'
                f'仅输出一个问题，不代答。提问方向：{question}'
            )
            context = (
                f'【候选人与岗位材料】\n{material}\n\n'
                f'【上一轮提问】\n{detail.turns[-1].content}\n\n'
                f'【候选人回答】\n{req.answer}'
            )
            messages = [dict(role='system', content=system), dict(role='user', content=context)]
            async for chunk in get_llm_gateway().stream_chat(messages, req.userLlm):
                emitted = True
                yield chunk
            if emitted:
                return
        except AppError:
            if emitted:
                yield '\n'
    for i in range(0, len(question), 8):
        yield question[i:i+8]
        await asyncio.sleep(0)


def local_report(detail, jd):
    pairs = list(zip(detail.turns[::2], detail.turns[1::2]))
    text = ' '.join(a.content for _, a in pairs)
    terms = keywords(jd)
    matches = terms.keys() & keywords(text).keys()
    scores = [
        ('technical_depth', '技术深度', len(keywords(text)) + text.count('因为'), '解释技术选择与备选方案'),
        ('project_authenticity', '项目细节', len(re.findall(r'\d+|负责|验证|排查', text)), '给出职责、指标和测量方式'),
        ('star_clarity', 'STAR 表达', sum(w in text for w in ['背景', '任务', '行动', '结果']), '按背景、任务、行动、结果组织回答'),
        ('jd_alignment', '岗位契合', round(4 * len(matches) / max(1, len(terms))), '用经历回应岗位要求'),
        ('adaptability', '追问应变', sum(a.followUpDepth > 0 and len(a.content) > 15 for _, a in pairs), '追问时补充新的具体证据'),
    ]
    dims = [dict(key=k, name=n, score=min(5, 1 + v), comment=hint) for k, n, v, hint in scores]
    score = sum(d['score'] for d in dims) * 4 if pairs else 0
    return InterviewReport(overallScore=score, recommendation='strong_hire' if score >= 85 else
        'hire' if score >= 70 else 'borderline' if score >= 55 else 'no_hire', dimensions=dims,
        strengths=[d['name'] for d in dims if d['score'] >= 4],
        weaknesses=[d['comment'] for d in dims if d['score'] < 4],
        turnReviews=[dict(question=q.content, answerSummary=a.content[:120], score=min(100, len(a.content)),
                          improvedAnswerHint='说明该结论的依据' if re.search(r'\d', a.content) else '补充可核实的结果指标')
                     for q, a in pairs], resumeFeedbackSuggestions=['在项目描述中补充本人职责和结果指标',
                     '结合实际经历说明岗位要求：' + jd[:48]], provider='local-fallback')


async def generate_rubric_report(detail, material, user_llm):
    if resolve_llm_config(user_llm).ready:
        try:
            data = dict(material=material, turns=[t.model_dump() for t in detail.turns])
            report = await structured('rubric', InterviewReport, data, user_llm)
            # InterviewReport 已校验五维完整性，部分轮次缺评时保留已有点评。
            report.provider = 'llm'
            return report
        except (AppError, ValueError):
            pass
    return local_report(detail, json.loads(material)['jobDescription'])
