"""Ollama AI 聊天 - 命令对象（写操作）"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LogUsageCommand:
    """记录使用日志命令"""

    provider_slug: str
    provider_name: str
    model: str
    request_type: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    status: str = "success"
    error_msg: str = ""
