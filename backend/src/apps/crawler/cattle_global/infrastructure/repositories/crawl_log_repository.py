"""采集日志仓储 —— 管理 crawl_log 表的读写。

提供：
- save_log(): 保存单条采集日志
- get_recent_logs(): 获取数据源最近的采集日志
- get_health_stats(): 获取数据源健康统计

实现领域层的 CrawlLogRepository 接口（backend.src.apps.crawler.cattle_global.domain.repositories.CrawlLogRepository）。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.domain.repositories import CrawlLogRepository as CrawlLogRepositoryABC
from backend.src.apps.crawler.cattle_global.domain.value_objects import CrawlLogStatus
from backend.src.db.models.crawl_log import CrawlLogORM, CrawlStatus

logger = logging.getLogger(__name__)

# 健康状态窗口：最近 7 天的日志用于计算成功率
_HEALTH_WINDOW_DAYS = 7

# domain 层 CrawlLogStatus → DB 层 CrawlStatus 映射
_STATUS_MAP: dict[CrawlLogStatus, CrawlStatus] = {
    CrawlLogStatus.SUCCESS: CrawlStatus.SUCCESS,
    CrawlLogStatus.FAILED: CrawlStatus.FAILED,
    CrawlLogStatus.SKIPPED: CrawlStatus.SKIPPED,
}


def _to_db_status(status: CrawlLogStatus) -> CrawlStatus:
    """将领域层的 CrawlLogStatus 转换为 DB 层的 CrawlStatus。"""
    return _STATUS_MAP.get(status, CrawlStatus.SUCCESS)


class CrawlLogRepository(CrawlLogRepositoryABC):
    """采集日志仓储（SQLAlchemy 实现）。

    使用 SQLAlchemy Session 读写 crawl_log 表，实现领域层 CrawlLogRepository 接口。
    用于调度器记录采集结果和健康检查 API 查询。
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    async def save_log(
        self,
        source_name: str,
        table_name: str = "all",
        status: CrawlLogStatus = CrawlLogStatus.SUCCESS,
        rows_inserted: int = 0,
        error_message: str | None = None,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
        level: str = "INFO",
        trace_id: str | None = None,
        duration_ms: int | None = None,
        http_status_code: int | None = None,
        exception_type: str | None = None,
        upstream_url: str | None = None,
    ) -> CrawlLogORM:
        """保存一条采集日志记录。

        Args:
            source_name: 数据源名称
            table_name: 表名，默认 "all"
            status: 采集状态（领域层枚举）
            rows_inserted: 本次插入行数
            error_message: 错误信息（仅 failed 时填写）
            started_at: 采集开始时间
            completed_at: 采集完成时间
            level: 日志级别 (INFO/WARN/ERROR)，默认 INFO
            trace_id: 请求追踪 ID，用于关联上下游调用链
            duration_ms: 采集耗时（毫秒）
            http_status_code: 外部 API HTTP 状态码
            exception_type: 异常类型（失败时填写，如 HTTPStatusError/TimeoutException）
            upstream_url: 上游请求 URL（失败时便于定位）

        Returns:
            保存后的 CrawlLogORM 实例
        """
        now = datetime.now(timezone.utc)
        db_status = _to_db_status(status)
        log_entry = CrawlLogORM(
            source_name=source_name,
            table_name=table_name,
            status=db_status,
            rows_inserted=rows_inserted,
            error_message=error_message,
            started_at=started_at or now,
            completed_at=completed_at or now,
            created_at=now,
            level=level,
            trace_id=trace_id,
            duration_ms=duration_ms,
            http_status_code=http_status_code,
            exception_type=exception_type,
            upstream_url=upstream_url,
        )
        self._session.add(log_entry)
        self._session.commit()
        logger.debug(
            "CrawlLog saved: source=%s, table=%s, status=%s, rows=%d",
            source_name,
            table_name,
            status.value,
            rows_inserted,
        )
        return log_entry

    async def get_recent_logs(
        self,
        source_name: str,
        limit: int = 10,
    ) -> list[CrawlLogORM]:
        """获取指定数据源最近的采集日志。

        Args:
            source_name: 数据源名称
            limit: 返回条数上限

        Returns:
            CrawlLogORM 列表，按 started_at 降序
        """
        return (
            self._session.query(CrawlLogORM)
            .filter_by(source_name=source_name)
            .order_by(desc(CrawlLogORM.started_at))
            .limit(limit)
            .all()
        )

    async def delete_logs(self, source_name: str) -> int:
        """清空指定数据源的全部采集日志。

        Args:
            source_name: 数据源名称

        Returns:
            被删除的日志条数
        """
        deleted = self._session.query(CrawlLogORM).filter_by(source_name=source_name).delete()
        self._session.commit()
        logger.info("Cleared %d crawl logs for %s", deleted, source_name)
        return int(deleted)

    async def get_health_stats(self, source_name: str) -> dict[str, Any]:
        """获取指定数据源的健康统计。

        基于最近 7 天的日志计算：
        - status: healthy / degraded / failed / unknown
        - latest_date: 最近一次成功采集的日期
        - rows_total: 最近一次成功采集的行数
        - last_collect_at: 最近一次采集时间
        - recent_success_rate: 最近 7 天的成功率
        - errors: 最近错误信息列表

        Args:
            source_name: 数据源名称

        Returns:
            健康统计字典
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=_HEALTH_WINDOW_DAYS)

        # 最近 7 天日志
        recent_logs = (
            self._session.query(CrawlLogORM)
            .filter(
                CrawlLogORM.source_name == source_name,
                CrawlLogORM.started_at >= cutoff,
            )
            .order_by(desc(CrawlLogORM.started_at))
            .all()
        )

        # 所有时间的最新成功日志
        latest_success = (
            self._session.query(CrawlLogORM)
            .filter_by(source_name=source_name, status=CrawlStatus.SUCCESS)
            .order_by(desc(CrawlLogORM.started_at))
            .first()
        )

        # 所有时间的最新日志（包括失败）
        latest_any = (
            self._session.query(CrawlLogORM)
            .filter_by(source_name=source_name)
            .order_by(desc(CrawlLogORM.started_at))
            .first()
        )

        # 计算成功率
        total_recent = len(recent_logs)
        success_recent = sum(1 for log in recent_logs if log.status == CrawlStatus.SUCCESS)
        success_rate = success_recent / total_recent if total_recent > 0 else 0.0

        # 计算健康状态
        if total_recent == 0:
            health_status = "unknown"
        elif success_recent == 0:
            health_status = "failed"
        elif success_rate >= 1.0:
            health_status = "healthy"
        else:
            health_status = "degraded"

        # 收集最近错误
        errors = [
            log.error_message for log in recent_logs[:5] if log.status == CrawlStatus.FAILED and log.error_message
        ]

        # 总行数（从所有时间统计）
        total_rows_result = (
            self._session.query(func.sum(CrawlLogORM.rows_inserted))
            .filter_by(source_name=source_name, status=CrawlStatus.SUCCESS)
            .scalar()
        )
        rows_total: int = int(total_rows_result) if total_rows_result else 0

        return {
            "name": source_name,
            "status": health_status,
            "latest_date": latest_success.started_at.strftime("%Y-%m-%d") if latest_success else None,
            "rows_total": rows_total,
            "last_collect_at": latest_any.started_at.isoformat() if latest_any else None,
            "recent_success_rate": round(success_rate, 2),
            "errors": errors,
        }
