"""Ollama AI 聊天领域 - 仓储接口"""

from __future__ import annotations

from abc import ABC, abstractmethod

from .entities import UsageLogEntry


class UsageLogRepository(ABC):
    """使用日志仓储抽象"""

    @abstractmethod
    def log(self, entry: UsageLogEntry) -> None:
        """记录一条使用日志"""
        ...
