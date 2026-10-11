"""LLM 大模型配置 - 领域实体（纯业务对象，无框架依赖）"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Provider:
    """
    LLM Provider 聚合根

    代表一个已配置的大模型服务商（如 OpenAI / 火山引擎 / Ollama）。
    """

    name: str
    slug: str
    provider_type: str  # ollama | openai_compat | anthropic
    base_url: str
    id: str | None = None
    api_key_encrypted: str | None = None
    default_model: str | None = None
    extra_headers: dict[str, str] = field(default_factory=dict)
    is_enabled: bool = True
    sort_order: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def is_ollama(self) -> bool:
        return self.provider_type == "ollama"

    @property
    def is_openai_compat(self) -> bool:
        return self.provider_type == "openai_compat"

    @property
    def is_anthropic(self) -> bool:
        return self.provider_type == "anthropic"


@dataclass
class Prompt:
    """
    大模型 Prompt 模板

    存储可复用的提示词模板。
    """

    name: str
    content: str
    id: int | None = None
    category: str = "通用"
    is_builtin: bool = False
    sort_order: int = 0
    created_at: str | None = None
    updated_at: str | None = None


@dataclass
class ModelInfo:
    """模型信息（从 Provider API 拉取）"""

    provider_slug: str
    model_id: str
    display_name: str | None = None


@dataclass(frozen=True)
class ProviderType:
    """Provider 类型值对象"""

    type: str
    label: str
    description: str
    default_base_url: str = ""
    headers_hint: str = ""


# 内置 Provider 类型目录
BUILTIN_PROVIDER_TYPES: list[ProviderType] = [
    ProviderType(
        type="ollama",
        label="Ollama（本地）",
        description="本地部署的 Ollama 模型，默认端口 11434",
        default_base_url="http://127.0.0.1:11434",
        headers_hint="无需额外 Headers",
    ),
    ProviderType(
        type="openai_compat",
        label="OpenAI 兼容",
        description="兼容 OpenAI /v1/chat/completions 的厂商",
        default_base_url="https://api.openai.com/v1",
        headers_hint='{"Authorization": "Bearer {api_key}"}',
    ),
    ProviderType(
        type="anthropic",
        label="Anthropic",
        description="Claude 系列模型，Messages API (/v1/messages)",
        default_base_url="https://api.anthropic.com",
        headers_hint='{"x-api-key": "{api_key}", "anthropic-version": "2023-06-01"}',
    ),
]
