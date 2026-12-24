from fastapi.testclient import TestClient

from app.main import app
from app.models import schemas
from scripts import check_api_docs


def test_domains_and_contract():
    models = check_api_docs.collect_schemas()
    for name in ['UserLlmConfig', 'RegisterRequest', 'GeneratedResumeData', 'ResumeDiffItem',
                 'InterviewReport', 'KnowledgeHit', 'ResumeTemplate', 'AdminEvent']:
        assert models[name] == set(getattr(schemas, name).model_fields)
    assert set(check_api_docs.domain_counts()) == {'common', 'auth', 'resume', 'ats', 'interview',
                                                    'kb', 'template', 'admin'}
    assert check_api_docs.main() == 0


def test_v1_errors():
    client = TestClient(app)
    for response in [client.post('/api/v1/resume/diagnose', json={}), client.get('/api/v1/unknown')]:
        body = response.json()
        assert body['code'] and isinstance(body['detail'], str)
        assert body['requestId'] == response.headers['X-Request-ID']
    assert isinstance(client.post('/api/generate-resume', json={'wordCount': -1}).json()['detail'], list)
