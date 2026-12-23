from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.models.schemas import GeneratedResumeData
from app.services import ats_engine, jd_tailor_service

resume = GeneratedResumeData(personalInfo={'name': '李'}, projects=[dict(id=3, description='开发 C++ 服务')],
                             summary='使用 Vue3', skills=[], honors=[], education=[], workExperience=[])
body = dict(resumeData=resume.model_dump(), jobDescription='开发工程师，要求熟悉 C++ Vue3 FastAPI 和 RTOS')
url = '/api/v1/resume/'


def test_rules():
    score, keywords, *_ = ats_engine.analyze(resume, body['jobDescription'])
    assert score == 49
    assert keywords.matchedKeywords == ['C++', 'Vue3']
    assert keywords.missingKeywords == ['FastAPI', 'RTOS']
    status, warnings = ats_engine.check_fact_grounding(resume, '', 'Redis QPS 提升 300%')
    assert status == 'needs_confirmation' and {'300%', 'Redis'} <= set(warnings)


@pytest.mark.parametrize('action,provider', [('diagnose', 'rule-only'), ('tailor', 'local-fallback')])
def test_offline(action, provider, monkeypatch):
    client = TestClient(app)
    data = client.post(url + action, json=body).json()
    assert data['meta']['provider'] == provider
    assert data.get('diffs') or data.get('evidenceMappings')
    monkeypatch.setattr(settings, 'auth_mode', 'required')
    assert client.post(url + action, json=body).status_code == 401


def test_online(monkeypatch):
    client = TestClient(app)
    mock = AsyncMock()
    monkeypatch.setattr(jd_tailor_service, 'get_llm_gateway', lambda: mock)
    payload = dict(body, userLlm=dict(apiUrl='https://example.org', apiKey='test', model='m'))
    mock.complete_json.return_value = dict(overallAdvice='补充', evidenceMappings=[dict(
        jdRequirement='Vue3', matchedQuote='Vue3', section='summary', matchLevel='strong', gapAdvice='')])
    assert client.post(url + 'diagnose', json=payload).json()['meta']['provider'] == 'llm'
    mock.complete_json.return_value = dict(diffs=[dict(section='projects', itemId=3, before='假',
                                                       after='提升 300%', reason='量化')])
    diff = client.post(url + 'tailor', json=payload).json()['diffs'][0]
    assert diff['before'] == '开发 C++ 服务' and '300%' in diff['warnings']
    assert mock.complete_json.await_count == 3


@pytest.mark.parametrize('quote,section,provider', [
    ('开发C++\n 服务', 'projects', 'llm'),
    ('开发 C++ 服务', 'summary', 'rule-only'),
    ('开发 C++ 服务提升 300%', 'projects', 'rule-only'),
    (' \n ', 'projects', 'rule-only'),
])
def test_diagnose_quote(monkeypatch, quote, section, provider):
    gateway = AsyncMock()
    monkeypatch.setattr(jd_tailor_service, 'get_llm_gateway', lambda: gateway)
    gateway.complete_json.return_value = dict(overallAdvice='建议', evidenceMappings=[dict(
        jdRequirement='C++', matchedQuote=quote, section=section, matchLevel='strong', gapAdvice='')])
    payload = dict(body, userLlm=dict(apiUrl='https://example.org', apiKey='test', model='m'))
    result = TestClient(app).post(url + 'diagnose', json=payload).json()
    assert result['meta']['provider'] == provider
    assert gateway.complete_json.await_args.kwargs['response_format'] == {'type': 'json_object'}
