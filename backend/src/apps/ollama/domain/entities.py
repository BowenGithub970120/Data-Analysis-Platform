"""Ollama AI 聊天领域 - 实体层

包含 Ollama 模块的核心领域实体。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class UsageLogEntry:
    """LLM 使用日志条目

    记录一次模型调用的消耗统计，用于计费和性能监控。
    """

    provider_slug: str
    provider_name: str
    model: str
    request_type: str  # chat | stream
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    status: str = "success"
    error_msg: str = ""
    id: int | None = None
    created_at: str | None = None
