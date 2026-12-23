import asyncio

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import settings
from app.core.config_resolver import resolve_llm_config
from app.core.errors import BadRequestError, RequestIDMiddleware, register_exception_handlers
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
