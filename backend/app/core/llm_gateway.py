import json
import logging
from time import perf_counter
from typing import AsyncIterator, Protocol

import httpx

from app.config import settings
from app.core.config_resolver import resolve_llm_config
from app.core.errors import (BadRequestError, UnauthorizedError,
                             UpstreamLlmError, UpstreamTimeoutError)
from app.services.llm_client import parse_json_from_llm

logger = logging.getLogger(__name__)


class LLMProvider(Protocol):
    async def complete_json(self, messages, user_llm=None, **options) -> dict: ...
    async def complete_text(self, messages, user_llm=None, **options) -> str: ...
    def stream_chat(self, messages, user_llm=None, **options) -> AsyncIterator[str]: ...


class OpenAICompatibleProvider:
    def __init__(self, client=None):
        try:
            self.client = client or httpx.AsyncClient(timeout=settings.llm_timeout)
        except ImportError as exc:
            raise UpstreamLlmError('当前代理配置不可用，请检查服务端网络设置') from exc

    async def _request(self, messages, user_llm, mode, *, config=None, timeout=None, **options):
        cfg = config or resolve_llm_config(user_llm)
        if not cfg.ready:
            raise UpstreamLlmError('服务端未配置模型接口,可在「我的」中改用自带 Key 模式')
        stream = mode == 'stream'
        headers = {'Authorization': f'Bearer {cfg.api_key}',
                   'Accept': 'text/event-stream' if stream else 'application/json'}
        payload = dict(messages=messages, model=cfg.model, stream=stream, **options)
        start = perf_counter()
        usage = None
        emitted = False
        try:
            for attempt in range(2):
                try:
                    async with self.client.stream('POST', cfg.api_url, json=payload, headers=headers,
                                                  timeout=timeout or settings.llm_timeout) as response:
                        if response.status_code == 401:
                            raise UnauthorizedError('API Key 无效或已过期')
                        if response.status_code == 400:
                            raise BadRequestError('上游 API 返回 400')
                        response.raise_for_status()
                        if not stream:
                            data = json.loads(await response.aread())
                            usage = data.get('usage')
                            content = data['choices'][0]['message']['content']
                            if not isinstance(content, str):
                                raise ValueError('模型输出非文本')
                            yield parse_json_from_llm(content) if mode == 'json' else content
                            return
                        async for line in response.aiter_lines():
                            if not line.startswith('data:'):
                                continue
                            raw = line[5:].strip()
                            if raw == '[DONE]':
                                return
                            try:
                                data = json.loads(raw)
                                usage = data.get('usage') or usage
                                text = data['choices'][0]['delta'].get('content')
                            except (ValueError, AttributeError, TypeError, IndexError, KeyError):
                                continue
                            if isinstance(text, str) and text:
                                emitted = True
                                yield text
                        return
                except httpx.TimeoutException as exc:
                    error = UpstreamTimeoutError('上游 LLM API 超时')
                    cause = exc
                except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError,
                        IndexError, AttributeError, RecursionError) as exc:
                    error = UpstreamLlmError('上游模型调用失败或输出格式异常')
                    cause = exc
                if emitted or attempt:
                    raise error from cause
        finally:
            logger.info('LLM latency_ms=%d usage=%s', (perf_counter() - start) * 1000, usage)

    async def _complete(self, messages, user_llm, mode, options):
        result = self._request(messages, user_llm, mode, **options)
        try:
            return await anext(result)
        finally:
            await result.aclose()

    async def complete_json(self, messages, user_llm=None, **options):
        return await self._complete(messages, user_llm, 'json', options)

    async def complete_text(self, messages, user_llm=None, **options):
        return await self._complete(messages, user_llm, 'text', options)

    def stream_chat(self, messages, user_llm=None, **options):
        return self._request(messages, user_llm, 'stream', **options)


_gateway = None


def get_llm_gateway() -> LLMProvider:
    global _gateway
    if _gateway is None:
        _gateway = OpenAICompatibleProvider()
    return _gateway


async def close_llm_gateway():
    global _gateway
    if _gateway:
        await _gateway.client.aclose()
        _gateway = None
