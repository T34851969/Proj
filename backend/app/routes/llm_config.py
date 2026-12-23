"""Operator-managed LLM configuration with hot reload and masked credentials."""
from __future__ import annotations

import time
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Depends
from app.deps import require_admin

from app.core.config_resolver import resolve_llm_config, ResolvedLlmConfig
from app.core.llm_gateway import get_llm_gateway
from app.core.errors import AppError
from app.models.schemas import (
    LlmConfigResponse,
    LlmConfigUpdate,
    LlmTestRequest,
    LlmTestResult,
)
from app.services import runtime_config_store, usage_store

router = APIRouter()

TEST_TIMEOUT_SECONDS = 10.0


def _mask_key(key: str) -> str:
    if not key:
        return ""
    tail = key[-4:] if len(key) > 8 else key[:2]
    return f"••••••••{tail}"


@router.get("/llm-config", response_model=LlmConfigResponse)
async def get_llm_config(admin: dict = Depends(require_admin)):
    cfg = resolve_llm_config()
    return LlmConfigResponse(
        apiUrl=cfg.api_url,
        model=cfg.model,
        hasKey=bool(cfg.api_key),
        keyMasked=_mask_key(cfg.api_key),
        source="runtime" if cfg.source == "runtime" else "env",
    )


@router.put("/llm-config", response_model=LlmConfigResponse)
async def update_llm_config(payload: LlmConfigUpdate, admin: dict = Depends(require_admin)):

    api_url = payload.apiUrl.strip()
    model = payload.model.strip()
    if not api_url or urlparse(api_url).scheme not in ("http", "https"):
        raise HTTPException(status_code=400, detail="API URL 须为 http(s) 地址")
    if not model:
        raise HTTPException(status_code=400, detail="请填写模型名称")

    runtime_config_store.save_llm_config(api_url, payload.apiKey.strip(), model)
    usage_store.record_event(admin, "llm_config_update", model)
    return await get_llm_config(admin)


@router.delete("/llm-config", response_model=LlmConfigResponse)
async def reset_llm_config(admin: dict = Depends(require_admin)):
    runtime_config_store.clear_llm_config()
    usage_store.record_event(admin, "llm_config_reset")
    return await get_llm_config(admin)


@router.post("/llm-config/test", response_model=LlmTestResult)
async def test_llm_config(payload: LlmTestRequest, admin: dict = Depends(require_admin)):
    """Send a minimal chat completion with the candidate (or saved) config."""

    cfg = resolve_llm_config()
    api_url = (payload.apiUrl or cfg.api_url or "").strip()
    api_key = (payload.apiKey or cfg.api_key or "").strip()
    model = (payload.model or cfg.model or "").strip()

    if not api_url or not api_key:
        return LlmTestResult(ok=False, message="API URL 或 API Key 未配置", latencyMs=0)

    started = time.monotonic()
    try:
        await get_llm_gateway().complete_text([dict(role='user', content='ping')],
            config=ResolvedLlmConfig(api_url, api_key, model, 'runtime'), max_tokens=8, timeout=TEST_TIMEOUT_SECONDS)
    except AppError as exc:
        return LlmTestResult(ok=False, message=exc.detail, latencyMs=int((time.monotonic() - started) * 1000))
    latency_ms = int((time.monotonic() - started) * 1000)
    return LlmTestResult(
        ok=True,
        message=f"连接成功（模型 {model}）",
        latencyMs=latency_ms,
    )
