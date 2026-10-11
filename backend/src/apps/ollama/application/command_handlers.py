"""Ollama AI 聊天 - 命令处理器（写操作）

API 层通过 CommandHandler 执行写操作，不直接接触 DB/Infrastructure。
依赖方向：application → domain → infrastructure
"""

from __future__ import annotations

import logging

from ..domain.entities import UsageLogEntry
from ..domain.repositories import UsageLogRepository
from .commands import LogUsageCommand

logger = logging.getLogger(__name__)


class OllamaCommandHandler:
    """Ollama 命令处理器

    负责所有 Ollama 相关的写操作：使用日志记录等。
    注意：聊天本身是外部服务调用（I/O），不属于写操作范畴。
    """

    def __init__(self, usage_repo: UsageLogRepository):
        self._usage_repo = usage_repo

    def handle_log_usage(self, cmd: LogUsageCommand) -> None:
        """处理记录使用日志"""
        entry = UsageLogEntry(
            provider_slug=cmd.provider_slug,
            provider_name=cmd.provider_name,
            model=cmd.model,
            request_type=cmd.request_type,
            prompt_tokens=cmd.prompt_tokens,
            completion_tokens=cmd.completion_tokens,
            latency_ms=cmd.latency_ms,
            status=cmd.status,
            error_msg=cmd.error_msg,
        )
        self._usage_repo.log(entry)
