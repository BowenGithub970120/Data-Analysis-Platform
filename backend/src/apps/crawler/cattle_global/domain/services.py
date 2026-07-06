"""领域服务 —— 协调领域对象、仓储接口与采集器，实现核心业务用例。

CattleGlobalDomainService 是 Cattle Global DDD 模式的业务编排中心：
- fetch_source: 对单个数据源执行采集
- fetch_all: 对所有 14 个数据源并行采集
- get_source_status: 查询单个数据源状态
- get_all_status: 查询所有数据源状态
- query_data: 查询已采集的数据
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.domain.entities import (
    DataSource,
    FetchResult,
    FetchTask,
)
from backend.src.apps.crawler.cattle_global.domain.repositories import (
    CrawlCheckpointRepository,
    DataQueryRepository,
    DataSourceRepository,
    FetchTaskRepository,
)
from backend.src.apps.crawler.cattle_global.domain.value_objects import FetchStatus
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector
from backend.src.apps.crawler.cattle_global.infrastructure.collectors import COLLECTOR_REGISTRY

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 领域服务
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class CattleGlobalDomainService:
    """Cattle Global 领域服务 —— 数据采集与查询的业务编排。

    职责：
    - 协调 DataSourceRepository / FetchTaskRepository 进行状态管理
    - 通过 COLLECTOR_REGISTRY 动态实例化采集器并执行采集
    - 提供数据查询的聚合入口

    不负责：
    - 具体的 HTTP 请求 / 文件解析（由 Collector 子类负责）
    - 数据库连接管理（由调用方通过 Session 注入）
    """

    def __init__(
        self,
        session: Session,
        source_repo: DataSourceRepository,
        task_repo: FetchTaskRepository,
        checkpoint_repo: CrawlCheckpointRepository,
        query_repo: DataQueryRepository,
    ) -> None:
        self._session = session
        self._source_repo = source_repo
        self._task_repo = task_repo
        self._checkpoint_repo = checkpoint_repo
        self._query_repo = query_repo
        # 采集进度回调（WebSocket 推送用）
        self._progress_callbacks: list[callable] = []
        # 并发控制：最多同时采集 3 个数据源
        self._semaphore: asyncio.Semaphore = asyncio.Semaphore(3)
        # 停止信号：{source_name: asyncio.Event}
        self._stop_events: dict[str, asyncio.Event] = {}

    # ━━━ 进度回调 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def on_progress(self, callback: callable) -> None:
        """注册进度回调。

        callback 签名: (source_name: str, status: str, message: str) -> None
        """
        self._progress_callbacks.append(callback)

    def _notify_progress(self, source_name: str, status: str, message: str) -> None:
        """通知所有已注册的进度回调。"""
        for cb in self._progress_callbacks:
            try:
                cb(source_name, status, message)
            except Exception:
                logger.warning("Progress callback failed for %s", source_name, exc_info=True)

    # ━━━ 数据源管理 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def get_source_status(self, source_name: str) -> dict[str, Any]:
        """查询单个数据源的状态。

        Args:
            source_name: 数据源名称

        Returns:
            {
                "source": str,
                "country": str,
                "source_type": str,
                "enabled": bool,
                "last_fetched": str | None,
                "table_count": int,
                "total_rows": int,
                "status": str,  # "idle" | "running" | "error"
                "tables": [{"table": str, "rows": int, "last_fetched": str | None}, ...]
            }
        """
        ds = await self._source_repo.get_by_name(source_name)
        if ds is None:
            raise ValueError(f"Unknown data source: {source_name}")

        # 获取 checkpoint 列表
        checkpoints = await self._checkpoint_repo.list_by_source(source_name)

        # 获取表统计
        tables = await self._query_repo.list_tables(source_name=source_name)
        total_rows = sum(t["row_count"] for t in tables)

        return {
            "source": ds.name,
            "country": ds.country,
            "source_type": ds.source_type.value,
            "enabled": ds.enabled,
            "last_fetched": ds.last_fetched.isoformat() if ds.last_fetched else None,
            "table_count": len(tables),
            "total_rows": total_rows,
            "status": "idle",
            "tables": [
                {
                    "table": t["table"],
                    "rows": t["row_count"],
                    "last_fetched": _get_cp_last_fetched(checkpoints, t["table"]),
                }
                for t in tables
            ],
        }

    async def get_all_status(self) -> list[dict[str, Any]]:
        """查询所有 14 个数据源的状态。

        Returns:
            状态字典列表
        """
        sources = await self._source_repo.get_all()
        results: list[dict[str, Any]] = []
        for ds in sources:
            try:
                status = await self.get_source_status(ds.name)
                results.append(status)
            except Exception as exc:
                logger.warning("Failed to get status for %s: %s", ds.name, exc)
                results.append({
                    "source": ds.name,
                    "country": ds.country,
                    "source_type": ds.source_type.value,
                    "enabled": ds.enabled,
                    "last_fetched": ds.last_fetched.isoformat() if ds.last_fetched else None,
                    "table_count": 0,
                    "total_rows": 0,
                    "status": "error",
                    "error": str(exc),
                    "tables": [],
                })
        return results

    # ━━━ 数据采集 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def fetch_source(
        self, source_name: str, *, full_refresh: bool = False
    ) -> FetchTask:
        """对单个数据源执行数据采集。

        流程：
        1. 从 COLLECTOR_REGISTRY 获取采集器类
        2. 创建采集任务（FetchTask）并持久化
        3. 实例化采集器并执行 collect()
        4. 更新任务状态和检查点

        Args:
            source_name: 数据源名称
            full_refresh: 是否全量刷新（忽略 checkpoint）

        Returns:
            采集任务实体（含执行结果）

        Raises:
            ValueError: 未知数据源或采集器未注册
        """
        # 验证数据源
        ds = await self._source_repo.get_by_name(source_name)
        if ds is None:
            raise ValueError(f"Unknown data source: {source_name}")

        if not ds.enabled:
            raise ValueError(f"Data source '{source_name}' is disabled")

        # 获取采集器类
        collector_cls = COLLECTOR_REGISTRY.get(source_name)
        if collector_cls is None:
            raise ValueError(f"No collector registered for source: {source_name}")

        # 创建停止信号
        stop_event = asyncio.Event()
        self._stop_events[source_name] = stop_event

        # 创建任务
        task = FetchTask(
            task_id=f"{source_name}:{uuid.uuid4().hex[:12]}",
            source_name=source_name,
            status=FetchStatus.PENDING,
        )
        task.start()
        await self._task_repo.save(task)

        self._notify_progress(source_name, "running", f"Starting fetch for {source_name}")

        # 执行采集
        try:
            collector: BaseCollector = collector_cls(self._session)
            result: FetchResult = await collector.collect(full_refresh=full_refresh)

            task.complete(rows_fetched=result.rows_inserted)
            await self._task_repo.save(task)

            # 更新数据源状态
            ds.mark_fetched(table_count=1)
            await self._source_repo.save(ds)

            self._notify_progress(
                source_name,
                "completed",
                f"{source_name}: {result.rows_inserted} rows inserted, "
                f"{result.rows_skipped} skipped, {result.rows_errors} errors, "
                f"{result.duration_seconds:.2f}s",
            )

            logger.info(
                "Fetch completed for %s: inserted=%d, skipped=%d, errors=%d, %.2fs",
                source_name,
                result.rows_inserted,
                result.rows_skipped,
                result.rows_errors,
                result.duration_seconds,
            )

        except Exception as exc:
            logger.exception("Fetch failed for %s", source_name)
            task.fail(str(exc))
            await self._task_repo.save(task)

            self._notify_progress(source_name, "failed", f"{source_name}: {exc}")

        finally:
            self._stop_events.pop(source_name, None)

        return task

    async def fetch_all(
        self,
        source_names: list[str] | None = None,
        *,
        full_refresh: bool = False,
    ) -> dict[str, FetchTask]:
        """对所有（或指定）数据源并行采集。

        使用 asyncio.Semaphore(3) 限制并发数，避免资源耗尽。

        Args:
            source_names: 要采集的数据源名称列表，None 表示全部 14 个
            full_refresh: 是否全量刷新（忽略 checkpoint）

        Returns:
            {source_name: FetchTask, ...}
        """
        if source_names is None:
            sources = await self._source_repo.get_all()
            source_names = [s.name for s in sources if s.enabled]

        if not source_names:
            raise ValueError("No enabled data sources to fetch")

        logger.info("Starting fetch_all for %d sources: %s", len(source_names), source_names)

        async def _fetch_one(name: str) -> FetchTask:
            """信号量包裹的单个数据源采集。"""
            async with self._semaphore:
                return await self.fetch_source(name, full_refresh=full_refresh)

        # 并行执行，但不使用 asyncio.gather 直接 await（允许部分失败）
        tasks_map: dict[str, asyncio.Task[FetchTask]] = {}
        for name in source_names:
            tasks_map[name] = asyncio.create_task(
                _fetch_one(name), name=f"fetch_{name}"
            )

        results: dict[str, FetchTask] = {}
        for name, task in tasks_map.items():
            try:
                results[name] = await task
            except Exception as exc:
                logger.exception("fetch_all: %s failed with exception", name)
                # 创建一个失败的 FetchTask
                failed_task = FetchTask(
                    task_id=f"{name}:error:{uuid.uuid4().hex[:8]}",
                    source_name=name,
                    status=FetchStatus.FAILED,
                    error_message=str(exc),
                )
                failed_task.start()
                failed_task.fail(str(exc))
                results[name] = failed_task

        succeeded = sum(1 for t in results.values() if t.status == FetchStatus.COMPLETED)
        failed = sum(1 for t in results.values() if t.status == FetchStatus.FAILED)
        logger.info("fetch_all done: %d succeeded, %d failed", succeeded, failed)

        return results

    async def stop_source(self, source_name: str) -> bool:
        """停止正在运行的数据源采集。

        Args:
            source_name: 数据源名称

        Returns:
            True 表示已发送停止信号，False 表示该数据源未在运行
        """
        stop_event = self._stop_events.get(source_name)
        if stop_event is None:
            logger.info("stop_source: %s is not running", source_name)
            return False

        logger.info("stop_source: sending stop signal to %s", source_name)
        stop_event.set()
        self._notify_progress(source_name, "stopped", f"Stop signal sent for {source_name}")
        return True

    # ━━━ 数据查询 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def query_data(
        self,
        source_name: str,
        table_name: str,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """分页查询指定数据源表的数据。

        Args:
            source_name: 数据源名称
            table_name: 表名
            filters: 列过滤条件
            page: 页码
            page_size: 每页条数

        Returns:
            {"rows": [...], "total": int, "page": int, "page_size": int}
        """
        return await self._query_repo.query_table(
            source_name=source_name,
            table_name=table_name,
            filters=filters,
            page=page,
            page_size=page_size,
        )

    async def get_table_schema(self, source_name: str, table_name: str) -> dict[str, Any]:
        """获取表结构。

        Args:
            source_name: 数据源名称
            table_name: 表名

        Returns:
            {"columns": [{"name": str, "type": str}, ...], "row_count": int}
        """
        return await self._query_repo.get_table_schema(
            source_name=source_name,
            table_name=table_name,
        )

    async def list_tables(self, source_name: str | None = None) -> list[dict[str, Any]]:
        """列出所有表（可按数据源过滤）。

        Args:
            source_name: 可选数据源名称过滤

        Returns:
            [{"source": str, "table": str, "full_name": str, "row_count": int}, ...]
        """
        return await self._query_repo.list_tables(source_name=source_name)

    async def get_stats(self, source_name: str | None = None) -> dict[str, Any]:
        """获取数据统计概览。

        Args:
            source_name: 可选数据源名称过滤

        Returns:
            {"total_sources": int, "total_tables": int, "total_rows": int,
             "last_updated": str | None}
        """
        return await self._query_repo.get_stats(source_name=source_name)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 工具函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _get_cp_last_fetched(
    checkpoints: list[Any], table_name: str
) -> str | None:
    """从 checkpoint 列表中查找指定表的最后采集时间。"""
    for cp in checkpoints:
        if cp.table_name == table_name and cp.last_fetched:
            return cp.last_fetched.isoformat()
    return None
