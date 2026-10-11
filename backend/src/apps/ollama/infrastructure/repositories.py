"""Ollama AI 聊天 - 仓储实现（SQLAlchemy）"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.src.db.models.llm_usage_log import LLMUsageLog as LLMUsageLogORM

from ..domain.entities import UsageLogEntry
from ..domain.repositories import UsageLogRepository


class SQLUsageLogRepository(UsageLogRepository):
    """使用日志仓储 - SQLAlchemy 实现"""

    def __init__(self, db: Session):
        self._db = db

    def log(self, entry: UsageLogEntry) -> None:
        """记录一条使用日志"""
        log = LLMUsageLogORM(
            provider_slug=entry.provider_slug,
            provider_name=entry.provider_name,
            model=entry.model,
            request_type=entry.request_type,
            prompt_tokens=entry.prompt_tokens,
            completion_tokens=entry.completion_tokens,
            latency_ms=entry.latency_ms,
            status=entry.status,
            error_msg=entry.error_msg,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._db.add(log)
        self._db.commit()
