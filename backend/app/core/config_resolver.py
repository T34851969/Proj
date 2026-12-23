from dataclasses import dataclass, field
from typing import Literal

from app.config import settings
from app.models.schemas import UserLlmConfig
from app.services import runtime_config_store


@dataclass(frozen=True)
class ResolvedLlmConfig:
    api_url: str
    api_key: str = field(repr=False)
    model: str
    source: Literal['byok', 'runtime', 'env', 'none']

    @property
    def ready(self) -> bool:
        return bool(self.api_url and self.api_key)


def resolve_llm_config(user_llm: UserLlmConfig | None = None) -> ResolvedLlmConfig:
    if user_llm:
        return ResolvedLlmConfig(user_llm.apiUrl or resolve_llm_config().api_url,
                                 user_llm.apiKey, user_llm.model, 'byok')
    override = runtime_config_store.get_llm_config()
    return ResolvedLlmConfig(
        override.get('apiUrl') or settings.llm_api_url,
        override.get('apiKey') or settings.llm_api_key,
        override.get('model') or settings.llm_model,
        'runtime' if override else ('env' if settings.llm_api_key else 'none'),
    )
