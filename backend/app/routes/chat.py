"""Chat endpoint — backend-managed LLM streaming proxy.

The backend holds LLM credentials and returns a simplified SSE stream:

    data: <delta text>\n\n
    ...
    data: [DONE]\n\n

Newlines inside a delta are escaped as continuation lines (`\ndata: `), the
client joins them back. Errors (missing config, upstream 4xx/5xx, timeout) are
raised BEFORE the StreamingResponse starts, so clients see real status codes
instead of a 200 followed by a broken stream.
"""

import json
from typing import AsyncIterator
from contextlib import aclosing

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.config import settings
from app.core.config_resolver import resolve_llm_config
from app.core.errors import AppError, UpstreamLlmError
from app.core.llm_gateway import get_llm_gateway
from app.models.schemas import ChatRequest
from app.services import usage_store

router = APIRouter()


async def parse_upstream_sse(raw_stream: AsyncIterator[str]) -> AsyncIterator[str]:
    """Convert OpenAI-compatible SSE into our simplified SSE protocol.

    Accepts `data: ` and `data:` lines, skips malformed JSON, guards empty
    `choices`, and always terminates with `data: [DONE]`.
    """
    buffer = ""
    async for chunk in raw_stream:
        buffer += chunk
        while "\n" in buffer:
            line, buffer = buffer.split("\n", 1)
            line = line.strip()
            if not line or not line.startswith("data:"):
                continue
            json_text = line[5:].strip()
            if json_text == "[DONE]":
                yield "data: [DONE]\n\n"
                return
            try:
                parsed = json.loads(json_text)
            except json.JSONDecodeError:
                continue
            choices = parsed.get("choices") or [{}]
            delta = (choices[0].get("delta") or {}).get("content")
            if delta:
                safe_delta = delta.replace("\r\n", "\n").replace("\n", "\ndata: ")
                yield f"data: {safe_delta}\n\n"
    # Upstream closed without [DONE]
    yield "data: [DONE]\n\n"


def _event(text):
    return 'data: ' + text.replace('\r\n', '\n').replace('\n', '\ndata: ') + '\n\n'


@router.post('/chat')
async def chat_endpoint(request: ChatRequest, raw: Request):
    config = resolve_llm_config(request.userLlm)
    if not config.ready:
        raise UpstreamLlmError('服务端未配置模型接口,可在「我的」中改用自带 Key 模式')
    usage_store.record_event(getattr(raw.state, 'user', None), 'chat')
    messages = [m.model_dump() for m in request.messages]
    options = dict(config=config, temperature=settings.chat_temperature, timeout=settings.chat_timeout)
    gateway = get_llm_gateway()
    stream = None
    if request.stream:
        stream = gateway.stream_chat(messages, **options)
        first = await anext(stream, None)  # Resolve upstream errors before sending HTTP 200.
    else:
        first = await gateway.complete_text(messages, **options)

    async def events():
        try:
            if stream is not None:
                async with aclosing(stream):
                    if first:
                        yield _event(first)
                    async for text in stream:
                        yield _event(text)
            elif first:
                yield _event(first)
        except AppError:
            pass
        yield _event('[DONE]')

    return StreamingResponse(events(), media_type='text/event-stream', headers={
        'Cache-Control': 'no-cache', 'Connection': 'keep-alive', 'X-Accel-Buffering': 'no',
    })
