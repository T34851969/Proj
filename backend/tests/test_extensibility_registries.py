from unittest.mock import Mock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config import settings
from app.core.config_resolver import resolve_llm_config
from app.main import app
from app.services import document_parser, knowledge_base, runtime_config_store
from app.services.rag_strategies import registry


def test_runtime():
    original = settings.llm_api_url, settings.llm_api_key, settings.llm_model
    key = uuid4().hex
    runtime_config_store.save_llm_config('https://example.org', key, 'model')
    assert original == (settings.llm_api_url, settings.llm_api_key, settings.llm_model)
    assert resolve_llm_config().api_key == key
    assert TestClient(app).get('/api/health').json()['provider'] == 'llm-configured'
    runtime_config_store.clear_llm_config()
    assert resolve_llm_config().source == 'none'


def test_registration(monkeypatch):
    monkeypatch.setattr(registry, '_strategies', registry._strategies.copy())
    strategy = Mock()
    strategy.retrieve.return_value = [{'id': 'custom'}]
    registry.register('test', strategy)
    assert 'test' in registry.list_names()
    monkeypatch.setattr(knowledge_base, 'get_config', lambda: Mock(matchAlgorithm='test'))
    assert knowledge_base.retrieve_context('query') == [{'id': 'custom'}]


def test_rrf(monkeypatch):
    lexical = [{'id': 'a'}, {'id': 'b'}]
    monkeypatch.setattr(registry.get('token-overlap'), 'retrieve', lambda *args: lexical)
    vector = registry.get('vector-cosine')
    monkeypatch.setattr(vector, 'retrieve', lambda *args: [{'id': 'b'}])
    hybrid = registry.get('hybrid-rrf')
    assert hybrid.retrieve('', None, 2)[0]['id'] == 'b'
    monkeypatch.setattr(vector, 'retrieve', lambda *args: None)
    assert hybrid.retrieve('', None, 2) == lexical


def test_parser(monkeypatch):
    monkeypatch.setattr(document_parser, 'parsers', document_parser.ParserRegistry())
    document_parser.parsers.register('.csv', lambda b: b',' in b, bytes.decode)
    assert document_parser.parse_file('a.CSV', b'a,b') == ('a.CSV', 'a,b')
