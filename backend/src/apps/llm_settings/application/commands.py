"""LLM 大模型配置 - 命令对象（写操作）

所有写操作通过 Command 表达，由 CommandHandler 执行。
API 层只负责构造 Command 并调用 Handler，不直接接触 DB 或 Infrastructure。
"""

from __future__ import annotations

from dataclasses import dataclass, field

# ── Provider 命令 ────────────────────────────────────


@dataclass
class CreateProviderCommand:
    """创建 Provider 命令"""

    name: str
    slug: str
    provider_type: str  # ollama | openai_compat | anthropic
    base_url: str
    api_key: str = ""
    default_model: str = ""
    extra_headers: dict[str, str] = field(default_factory=dict)
    is_enabled: bool = True
    sort_order: int = 0


@dataclass
class UpdateProviderCommand:
    """更新 Provider 命令

    api_key 特殊值约定：
      - "__KEEP__" : 保持原有密钥不变
      - ""         : 清空密钥
      - 其他值      : 替换为新密钥
    """

    provider_id: str
    name: str
    slug: str
    provider_type: str
    base_url: str
    api_key: str = ""
    default_model: str = ""
    extra_headers: dict[str, str] = field(default_factory=dict)
    is_enabled: bool = True
    sort_order: int = 0


@dataclass
class DeleteProviderCommand:
    """删除 Provider 命令"""

    provider_id: str


@dataclass
class TestConnectionCommand:
    """测试 Provider 连接命令

    若提供 provider_id 则从 DB 读取配置；否则使用传入的参数。
    """

    provider_type: str
    base_url: str
    provider_id: str = ""
    api_key: str = ""


# ── Prompt 命令 ──────────────────────────────────────


@dataclass
class CreatePromptCommand:
    """创建 Prompt 模板命令"""

    name: str
    category: str
    content: str
    sort_order: int = 9999


@dataclass
class UpdatePromptCommand:
    """更新 Prompt 模板命令"""

    prompt_id: int
    name: str = ""
    category: str = ""
    content: str = ""


@dataclass
class DeletePromptCommand:
    """删除 Prompt 模板命令"""

    prompt_id: int


# ── Usage Log 命令 ───────────────────────────────────


@dataclass
class LogUsageCommand:
    """记录 LLM 使用日志命令"""

    provider_slug: str
    provider_name: str
    model: str
    request_type: str  # chat | stream | ...
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    status: str = "success"
    error_msg: str = ""
