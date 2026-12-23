import asyncio

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import settings
from app.core.config_resolver import resolve_llm_config
from app.core.errors import (BadRequestError, RequestIDMiddleware, UnauthorizedError,
                             UpstreamLlmError, register_exception_handlers)
from app.core.llm_gateway import OpenAICompatibleProvider
from app.models.schemas import UserLlmConfig
from app.services import runtime_config_store
from app.storage.sqlite import SQLiteDatabase


def test_error():
    app = FastAPI()
    register_exception_handlers(app)
    app.add_middleware(RequestIDMiddleware)

    @app.get('/')
    def fail():
        raise BadRequestError('无效输入')

    r = TestClient(app).get('/')
    assert r.status_code == 400
    assert r.json() == dict(code='BAD_REQUEST', detail='无效输入', requestId=r.headers['X-Request-ID'])


def test_priority(monkeypatch):
    assert resolve_llm_config().source == 'none'
    monkeypatch.setattr(settings, 'llm_api_key', 'env')
    assert resolve_llm_config().source == 'env'
    runtime_config_store.save_llm_config('https://example.org', 'runtime', 'm')
    assert resolve_llm_config().source == 'runtime'
    user = UserLlmConfig(apiUrl='https://example.org', apiKey='user', model='m')
    assert resolve_llm_config(user).api_key == 'user'


def test_migration(tmp_path):
    db = SQLiteDatabase(lambda: tmp_path / 'test.db', [(2, 'INSERT INTO t VALUES (1)'),
                                                       (1, 'CREATE TABLE t(x)')])
    for _ in range(2):
        with db.connection() as conn:
            assert conn.execute('PRAGMA user_version').fetchone() == (2,)
            assert conn.execute('SELECT * FROM t').fetchall() == [(1,)]
        db.reset_state()


def test_gateway():
    responses = iter([httpx.Response(503), httpx.Response(200, json={
        'choices': [{'message': {'content': '~~~ {"a":1} ~~~'}}]}),
        httpx.Response(200, text='data:{"choices":[{"delta":{"content":"好"}}]}\n\ndata: [DONE]\n')])

    async def run():
        user = UserLlmConfig(apiUrl='https://example.org', apiKey='user', model='m')
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: next(responses))) as client:
            gateway = OpenAICompatibleProvider(client)
            assert await gateway.complete_json([], user) == {'a': 1}
            assert [s async for s in gateway.stream_chat([], user)] == ['好']

    asyncio.run(run())


def test_empty_runtime_url_uses_env(monkeypatch):
    monkeypatch.setattr(settings, 'llm_api_url', 'https://example.org/env')
    monkeypatch.setattr(runtime_config_store, 'get_llm_config', lambda: {'apiUrl': '', 'apiKey': 'runtime'})
    config = resolve_llm_config()
    assert config.api_url == settings.llm_api_url and config.api_key == 'runtime'


@pytest.mark.parametrize('status,error,attempts', [
    (400, BadRequestError, 1), (401, UnauthorizedError, 1), (500, UpstreamLlmError, 2),
])
def test_gateway_error_summary(status, error, attempts):
    user = UserLlmConfig(apiUrl='https://example.org', apiKey='private-token', model='m')
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(status, json={'error': {
            'message': f'模型不可用 {user.apiKey} Bearer another-token',
            'api_key': 'secret-value', 'extra': 'x' * 300 + '末尾',
        }})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            gateway = OpenAICompatibleProvider(client)
            with pytest.raises(error) as caught:
                if status == 500:
                    await anext(gateway.stream_chat([], user))
                else:
                    await gateway.complete_text([], user)
            prefix, summary = caught.value.detail.split(': ', 1)
            assert prefix == f'上游 API 返回 {status}'
            assert len(summary) == 200 and '模型不可用' in summary
            assert all(value not in summary for value in (user.apiKey, 'another-token', 'secret-value', '末尾'))
            assert len(calls) == attempts

    asyncio.run(run())
