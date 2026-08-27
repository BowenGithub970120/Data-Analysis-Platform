"""采集日志 & 健康检查 Handler。

封装 CrawlLogRepository 的 infrastructure 调用,
供 api/router.py 的健康检查和采集日志端点使用。

DDD 分层:
  api/router.py → application/handlers/crawl_health_handler.py → infrastructure/
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.domain.services import _SOURCE_NAME_ALIAS
from backend.src.apps.crawler.cattle_global.infrastructure.collectors import ALL_SOURCES
from backend.src.apps.crawler.cattle_global.infrastructure.repositories.crawl_log_repository import (
    CrawlLogRepository,
)

logger = logging.getLogger(__name__)


class CrawlHealthHandler:
    """采集日志和健康检查处理器。

    封装 CrawlLogRepository 的所有 infrastructure 调用。
    """

    def __init__(self, session: Session) -> None:
        self._repo = CrawlLogRepository(session)
        self._session = session

    @property
    def repo(self) -> CrawlLogRepository:
        """暴露底层仓储,供直接调用(兼容旧模式)。"""
        return self._repo

    async def get_all_sources_health(self) -> dict[str, Any]:
        """获取所有数据源的健康状态。

        基于 crawl_log 表计算每个数据源的:
        - status: healthy / degraded / failed / unknown
        - latest_date: 最近一次成功采集的日期
        - rows_total: 累计采集行数
        - last_collect_at: 最近一次采集时间
        - recent_success_rate: 最近 7 天成功率

        Returns:
            {
                "sources": [{source_health}, ...],
                "summary": {"healthy": N, "degraded": N, "failed": N, "unknown": N}
            }
        """
        sources: list[dict[str, Any]] = []
        summary: dict[str, int] = {"healthy": 0, "degraded": 0, "failed": 0, "unknown": 0}

        for source_name in ALL_SOURCES:
            try:
                stats = await self._repo.get_health_stats(source_name)
                sources.append(stats)
                status = stats.get("status", "unknown")
                if status in summary:
                    summary[status] += 1
            except Exception as exc:
                logger.warning("Failed to get health stats for %s: %s", source_name, exc)
                sources.append(
                    {
                        "name": source_name,
                        "status": "unknown",
                        "latest_date": None,
                        "rows_total": 0,
                        "last_collect_at": None,
                        "recent_success_rate": 0.0,
                        "errors": [str(exc)],
                    }
                )
                summary["unknown"] += 1

        return {"sources": sources, "summary": summary}

    async def get_source_health(self, source_name: str) -> dict[str, Any]:
        """获取单个数据源的详细健康信息。

        包含健康统计 + 最近 10 条采集日志。

        Args:
            source_name: 数据源名称(如 'brazil')

        Returns:
            {
                "name": str,
                "status": str,
                "latest_date": str | None,
                "rows_total": int,
                "last_collect_at": str | None,
                "recent_success_rate": float,
                "errors": list[str],
                "recent_logs": [...],
            }

        Raises:
            ValueError: 数据源名称不在已知列表中
        """
        # 审计 #16：别名（japan→japan_estat）解析后再查日志，保证前后端路径对齐
        resolved = _SOURCE_NAME_ALIAS.get(source_name, source_name)
        stats = await self._repo.get_health_stats(resolved)

        # 附加最近的采集日志
        recent_logs = await self._repo.get_recent_logs(resolved, limit=10)
        stats["recent_logs"] = [
            {
                "id": log.id,
                "table_name": log.table_name,
                "status": log.status.value if log.status else "unknown",
                "rows_inserted": log.rows_inserted,
                "started_at": log.started_at.isoformat() if log.started_at else None,
                "completed_at": log.completed_at.isoformat() if log.completed_at else None,
                "error_message": log.error_message,
            }
            for log in recent_logs
        ]

        return stats

    async def get_crawl_logs(self, source_name: str, limit: int = 200) -> list[Any]:
        """获取指定数据源的最近采集日志。

        Args:
            source_name: 数据源名称（别名如 japan 会解析到 japan_estat）
            limit: 返回条数上限(默认 200)

        Returns:
            CrawlLogORM 记录列表
        """
        resolved = _SOURCE_NAME_ALIAS.get(source_name, source_name)
        return await self._repo.get_recent_logs(resolved, limit=limit)

    async def clear_crawl_logs(self, source_name: str) -> int:
        """清空指定数据源的全部采集日志。

        Args:
            source_name: 数据源名称（别名如 japan 会解析到 japan_estat）

        Returns:
            已删除的记录数
        """
        resolved = _SOURCE_NAME_ALIAS.get(source_name, source_name)
        return await self._repo.delete_logs(resolved)

    @staticmethod
    def is_known_source(source_name: str) -> bool:
        """检查数据源名称是否在已知列表中。

        审计 #16：先做别名解析（services._SOURCE_NAME_ALIAS，如 'japan'→'japan_estat'），
        再校验 COLLECTOR_REGISTRY —— 否则前端读 logs/japan、/sources/japan/health 会 404。
        """
        resolved = _SOURCE_NAME_ALIAS.get(source_name, source_name)
        return resolved in ALL_SOURCES

    @staticmethod
    def get_all_source_names() -> list[str]:
        """返回所有已知数据源名称列表（含前端别名 key，便于错误提示）。"""
        return sorted(set(ALL_SOURCES) | set(_SOURCE_NAME_ALIAS.keys()))
