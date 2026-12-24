import json
from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services import interview_engine as engine, interview_store, jd_tailor_service

url = '/api/v1/interviews'
body = dict(jobDescription='熟悉嵌入式开发与 RTOS', focusExperience='单片机开发', maxQuestions=3)


def login(name):
    client = TestClient(app)
    r = client.post('/api/auth/register', json=dict(username=name, password=uuid4().hex))
    client.headers['Authorization'] = 'Bearer ' + r.json()['token']
    return client


def test_flow():
    client = login('interview1')
    r = client.post(url, json=body)
    assert r.status_code == 201
    path = url + '/' + r.json()['id']
    for i in range(9):
        response = client.post(path + '/turns', json={'answer': '负责 RTOS 任务调度'})
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ')]
        action = events[0]['action']
        assert action == ('wrap_up' if i == 8 else 'next_topic' if i % 3 == 2 else 'follow_up')
        assert events[0]['followUpDepth'] <= 2
        detail = client.get(path).json()
        assert detail['turns'][-1]['content'] == ''.join(e['text'] for e in events[1:-1])
        assert detail['turns'][-1]['id'] == events[-1]['turnId']
    assert client.post(path + '/turns', json={'answer': '结束'}).status_code == 409
    report = client.post(path + '/finish', json={}).json()
    assert len(report['dimensions']) == 5 and len(report['turnReviews']) == 9
    assert client.get(path).json()['report'] == report
    assert client.get(url).json()[0]['status'] == 'completed'
    assert client.delete(path).status_code == 204
    with interview_store.db.connection() as conn:
        assert not conn.execute('SELECT * FROM interview_turns').fetchall()


def test_isolation():
    assert TestClient(app).get(url).status_code == 401
    a, b = login('interviewA'), login('interviewB')
    path = url + '/' + a.post(url, json=body).json()['id']
    assert b.get(url).json() == []
    assert b.get(path).status_code == b.delete(path).status_code == 404
    assert a.get(path).status_code == 200


def test_online(monkeypatch):
    client = login('interview3')
    gateway = AsyncMock()
    monkeypatch.setattr(jd_tailor_service, 'get_llm_gateway', lambda: gateway)
    monkeypatch.setattr(engine, 'get_llm_gateway', lambda: gateway)
    keys = ['technical_depth', 'project_authenticity', 'star_clarity', 'jd_alignment', 'adaptability']
    plan = [dict(topic=str(i), question=f'如何测试{i}？') for i in range(4)]
    gateway.complete_json.side_effect = [
        dict(plan=plan),
        dict(action='follow_up', briefNote='补充'),
        dict(action='next_topic', briefNote='完成'),
        dict(overallScore=80, recommendation='hire', provider='llm', strengths=[], weaknesses=[],
             dimensions=[dict(key=k, name=k, score=4, comment='好') for k in keys],
             turnReviews=[dict(question='如何测试0？', answerSummary='测试', score=80, improvedAnswerHint='补充')],
             resumeFeedbackSuggestions=[]),
    ]
    requests = []

    async def stream(messages, user_llm):
        requests.append(messages)
        yield '下一题'

    gateway.stream_chat = stream
    user = dict(apiUrl='https://example.org', apiKey=uuid4().hex, model='mock')
    data = client.post(url, json=dict(body, userLlm=user)).json()
    assert data['plan'] == plan[:3]
    assert data['turns'][0]['content'] == '如何测试0？'
    path = url + '/' + data['id']
    assert '下一题' in client.post(path + '/turns', json=dict(answer='测试', userLlm=user)).text
    system, context = requests[0]
    assert 'technical' in system['content'] and '提问方向' in system['content']
    assert context['content'].startswith('【候选人与岗位材料】\n')
    assert context['content'].endswith('\n\n【上一轮提问】\n如何测试0？\n\n【候选人回答】\n测试')
    assert '下一题' in client.post(path + '/turns', json=dict(answer='补充测试', userLlm=user)).text
    report = client.post(path + '/finish', json=dict(userLlm=user)).json()
    assert report['provider'] == 'llm' and len(report['turnReviews']) == 1
    assert report['turnReviews'][0]['answerSummary'] == '测试'
    with interview_store.db.connection() as conn:
        assert user['apiKey'] not in str(conn.execute('SELECT * FROM interview_sessions').fetchall())
