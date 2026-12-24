"""Compatibility exports for OpenAI-compatible model callers."""

from typing import Any, Dict, Optional
import json


def parse_json_from_llm(content: str) -> Dict[str, Any]:
    """Parse JSON from LLM output, tolerating markdown fences and prose.

    Raises ValueError when no JSON object can be recovered.
    """
    if not content or not content.strip():
        raise ValueError("LLM 返回内容为空")

    text = content.strip()

    # 1) direct parse
    try:
        result = json.loads(text)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    # 2) strip markdown code fences (```json ... ```)
    fenced = text
    if "```" in fenced:
        parts = fenced.split("```")
        # prefer a fenced block that was tagged json, else the largest block
        candidates = [p for p in parts[1::2] if p.strip()]
        if candidates:
            fenced = candidates[0]
            if fenced.lstrip().lower().startswith("json"):
                fenced = fenced.lstrip()[4:]
            fenced = fenced.strip()
    try:
        result = json.loads(fenced)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    # 3) extract the first balanced {...} block
    start = text.find("{")
    if start != -1:
        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(text)):
            ch = text[i]
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if ch == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        result = json.loads(text[start : i + 1])
                        if isinstance(result, dict):
                            return result
                    except json.JSONDecodeError:
                        break
                    break

    raise ValueError(f"无法从 LLM 输出中解析 JSON: {text[:200]!r}")


async def call_openai_compatible(
    system_prompt: str,
    user_prompt: str,
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.4,
    expect_json: bool = True,
) -> Dict[str, Any] | None:
    from app.core.config_resolver import resolve_llm_config, ResolvedLlmConfig
    from app.core.llm_gateway import get_llm_gateway

    cfg = resolve_llm_config()
    config = ResolvedLlmConfig(api_url or cfg.api_url, api_key or cfg.api_key, model or cfg.model, cfg.source)
    if not config.ready:
        return None
    messages = [dict(role='system', content=system_prompt), dict(role='user', content=user_prompt)]
    gateway = get_llm_gateway()
    if expect_json:
        return await gateway.complete_json(messages, config=config, temperature=temperature,
                                           response_format={'type': 'json_object'})
    return {'content': await gateway.complete_text(messages, config=config, temperature=temperature)}
