from __future__ import annotations

from typing import Any, List, Literal, Optional
from pydantic import BaseModel, Field, ValidationInfo


class UserLlmConfig(BaseModel):
    """用户自带模型配置(BYOK):仅当次请求转发,服务端不落库不记明文。"""
    apiUrl: str = Field(..., max_length=512)
    apiKey: str = Field(..., min_length=1, max_length=512)
    model: str = Field(..., min_length=1, max_length=128)


def _none_to_empty(v: Any, info: ValidationInfo) -> Any:
    """LLM/前端数据里显式 null 一律按空串处理,避免校验 500。"""
    if v is None and info.field_name != "id":
        return ""
    return v


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(..., min_length=1, description="对话消息列表")
    stream: bool = Field(default=True, description="是否流式返回")
    userLlm: Optional[UserLlmConfig] = Field(default=None, description="用户自带模型配置(可选)")


class HealthResponse(BaseModel):
    ok: bool
    now: str
    provider: str
    embedding: str = "unknown"
    auth: str = "disabled"
