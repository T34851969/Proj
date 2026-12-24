import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.core.errors import AppError, UnauthorizedError
from app.deps import require_user
from app.models.schemas import (InterviewCreateRequest, InterviewFinishRequest, InterviewReport,
                                InterviewSessionDetail, InterviewSessionMeta, InterviewTurnRequest)
from app.services import interview_engine as engine, interview_store as store

router = APIRouter(prefix='/v1/interviews')
_active = set()


def owner(request: Request):
    user = require_user(request)
    if not user['id']:
        raise UnauthorizedError('请登录后使用面试记录')
    return user['id']


def check_idle(session_id):
    if session_id in _active:
        raise AppError(409, 'BUSY', '面试正在处理请求')


@router.post('', status_code=201, response_model=InterviewSessionDetail)
async def create(payload: InterviewCreateRequest, uid=Depends(owner)):
    return await engine.create(payload, uid)


@router.get('', response_model=list[InterviewSessionMeta])
def history(uid=Depends(owner)):
    return store.history(uid)


@router.get('/{session_id}', response_model=InterviewSessionDetail)
def detail(session_id: str, uid=Depends(owner)):
    return store.load(uid, session_id)[0]


@router.delete('/{session_id}', status_code=204)
async def delete(session_id: str, uid=Depends(owner)):
    check_idle(session_id)
    store.delete(uid, session_id)


def event(name, data):
    return f'event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n'


@router.post('/{session_id}/turns')
async def answer(session_id: str, payload: InterviewTurnRequest, uid=Depends(owner)):
    session, material = store.load(uid, session_id)
    check_idle(session_id)
    prev = session.turns[-1]
    if session.report or prev.action == 'wrap_up':
        raise AppError(409, 'CLOSED', '本场问答已结束')
    _active.add(session_id)

    async def events():
        try:
            decision = await engine.decide_next_action(session, payload)
            yield event('decision', decision)
            chunks = []
            async for chunk in engine.stream_interviewer_reply(session, material, decision, payload):
                chunks.append(chunk)
                yield event('delta', dict(text=chunk))
            idx = decision['topicIndex']
            reply = engine.turn('assistant', ''.join(chunks), idx, decision['followUpDepth'], decision['action'])
            offset = len(session.turns)
            session.turns.extend([engine.turn('user', payload.answer, prev.topicIndex, prev.followUpDepth, 'answer'), reply])
            session.currentTopicIndex = idx
            store.save(uid, session, offset=offset)
            yield event('done', dict(turnId=reply.id, status=session.status, currentTopicIndex=idx))
        finally:
            _active.discard(session_id)

    return StreamingResponse(events(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@router.post('/{session_id}/finish', response_model=InterviewReport)
async def finish(session_id: str, payload: InterviewFinishRequest, uid=Depends(owner)):
    session, material = store.load(uid, session_id)
    if session.report:
        return session.report
    check_idle(session_id)
    _active.add(session_id)
    try:
        session.report = await engine.generate_rubric_report(session, material, payload.userLlm)
        session.status = 'completed'
        store.save(uid, session, offset=len(session.turns))
        return session.report
    finally:
        _active.discard(session_id)
