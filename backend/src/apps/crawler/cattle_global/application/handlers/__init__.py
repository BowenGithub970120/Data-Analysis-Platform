"""应用层 —— CQRS 处理器。

Handler 是命令/查询的执行者，委托给领域服务完成实际业务逻辑。
Handler 不包含业务规则，只做编排和适配。

同时提供 build_service() 工厂函数,封装 infrastructure 层依赖注入,
供 api 层使用。
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.application.commands import (
    FetchAllCommand,
    FetchSourceCommand,
    StopSourceCommand,
)
from backend.src.apps.crawler.cattle_global.application.queries import (
    GetAllStatusQuery,
    GetSourceStatusQuery,
    GetStatsQuery,
    GetTableSchemaQuery,
    ListTablesQuery,
    QueryDataQuery,
)
from backend.src.apps.crawler.cattle_global.domain.entities import FetchTask
from backend.src.apps.crawler.cattle_global.domain.services import CattleGlobalDomainService
from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    SqlCrawlCheckpointRepository,
    SqlDataQueryRepository,
    SqlDataSourceRepository,
    SqlFetchTaskRepository,
)

logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 工厂函数：构建领域服务(封装 infrastructure 依赖注入)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def build_service(
    session: Session,
    ws_broadcast_fn: Any = None,
) -> CattleGlobalDomainService:
    """从 Session 构建完整的领域服务。

    注入 4 个仓储实现，注册 WebSocket 进度回调。

    SqlDataQueryRepository 不再需要 Session 参数用于数据查询
    （改为 sqlite3 直连源 DB），但保留 Session 用于 get_stats()
    中读取 crawl_checkpoint 表。

    Args:
        session: SQLAlchemy Session
        ws_broadcast_fn: 可选的 WebSocket 广播回调函数

    Returns:
        配置好的 CattleGlobalDomainService 实例
    """
    source_repo = SqlDataSourceRepository(session)
    task_repo = SqlFetchTaskRepository(session)
    checkpoint_repo = SqlCrawlCheckpointRepository(session)
    query_repo = SqlDataQueryRepository(session=session)

    service = CattleGlobalDomainService(
        session=session,
        source_repo=source_repo,
        task_repo=task_repo,
        checkpoint_repo=checkpoint_repo,
        query_repo=query_repo,
    )

    # 注册 WebSocket 进度推送(如果提供了回调)
    if ws_broadcast_fn is not None:

        def _ws_progress(source_name: str, status: str, message: str) -> None:
            ws_broadcast_fn(
                {
                    "type": "progress",
                    "sourceName": source_name,
                    "status": status,
                    "message": message,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        service.on_progress(_ws_progress)

    return service


class FetchSourceHandler:
    """处理 FetchSourceCommand —— 对单个数据源执行采集。"""

    def __init__(self, service: CattleGlobalDomainService) -> None:
        self._service = service

    async def handle(self, command: FetchSourceCommand) -> dict[str, Any]:
        """执行单个数据源采集。

        Args:
            command: 采集命令

        Returns:
            {
                "success": bool,
                "task_id": str,
                "source_name": str,
                "status": str,
                "rows_fetched": int,
                "error": str | None,
            }
        """
        try:
            task: FetchTask = await self._service.fetch_source(command.source_name, full_refresh=command.full_refresh)
            return {
                "success": task.status.value == "completed",
                "task_id": task.task_id,
                "source_name": task.source_name,
                "status": task.status.value,
                "rows_fetched": task.rows_fetched,
                "error": task.error_message,
            }
        except ValueError as exc:
            logger.warning("FetchSourceHandler: %s", exc)
            return {
                "success": False,
                "task_id": "",
                "source_name": command.source_name,
                "status": "failed",
                "rows_fetched": 0,
                "error": str(exc),
            }
        except Exception as exc:
            logger.exception("FetchSourceHandler: unexpected error for %s", command.source_name)
            return {
                "success": False,
                "task_id": "",
                "source_name": command.source_name,
                "status": "failed",
                "rows_fetched": 0,
                "error": str(exc),
            }


class FetchAllHandler:
    """处理 FetchAllCommand —— 对所有（或指定）数据源并行采集。"""

    def __init__(self, service: CattleGlobalDomainService) -> None:
        self._service = service

    async def handle(self, command: FetchAllCommand) -> dict[str, Any]:
        """执行批量数据源采集。

        Args:
            command: 批量采集命令

        Returns:
            {
                "success": bool,
                "total": int,
                "succeeded": int,
                "failed": int,
                "tasks": [
                    {"source_name": str, "status": str, "rows_fetched": int, "error": str | None},
                    ...
                ],
            }
        """
        try:
            source_names = command.source_names if command.source_names else None
            results = await self._service.fetch_all(source_names=source_names, full_refresh=command.full_refresh)

            tasks_list: list[dict[str, Any]] = []
            succeeded = 0
            failed = 0
            for name, task in results.items():
                is_ok = task.status.value == "completed"
                if is_ok:
                    succeeded += 1
                else:
                    failed += 1
                tasks_list.append(
                    {
                        "source_name": name,
                        "status": task.status.value,
                        "rows_fetched": task.rows_fetched,
                        "error": task.error_message,
                    }
                )

            return {
                "success": failed == 0,
                "total": len(results),
                "succeeded": succeeded,
                "failed": failed,
                "tasks": tasks_list,
            }
        except ValueError as exc:
            logger.warning("FetchAllHandler: %s", exc)
            return {
                "success": False,
                "total": 0,
                "succeeded": 0,
                "failed": 0,
                "tasks": [],
                "error": str(exc),
            }
        except Exception as exc:
            logger.exception("FetchAllHandler: unexpected error")
            return {
                "success": False,
                "total": 0,
                "succeeded": 0,
                "failed": 0,
                "tasks": [],
                "error": str(exc),
            }


class GetSourceStatusHandler:
    """处理 GetSourceStatusQuery —— 查询单个数据源状态。"""

    def __init__(self, service: CattleGlobalDomainService) -> None:
        self._service = service

    async def handle(self, query: GetSourceStatusQuery) -> dict[str, Any]:
        """查询单个数据源状态。

        Args:
            query: 状态查询

        Returns:
            数据源状态字典
        """
        try:
            return await self._service.get_source_status(query.source_name)
        except ValueError as exc:
            logger.warning("GetSourceStatusHandler: %s", exc)
            return {"error": str(exc), "source": query.source_name}
        except Exception as exc:
            logger.exception("GetSourceStatusHandler: unexpected error")
            return {"error": str(exc), "source": query.source_name}


class GetAllStatusHandler:
    """处理 GetAllStatusQuery —— 查询所有数据源状态。"""

    def __init__(self, service: CattleGlobalDomainService) -> None:
        self._service = service

    async def handle(self, query: GetAllStatusQuery) -> dict[str, Any]:
        """查询所有数据源状态。

        Args:
            query: 全部状态查询

        Returns:
            {"success": True, "data": [...], "total": int}
        """
        try:
            data = await self._service.get_all_status()
            return {"success": True, "data": data, "total": len(data)}
        except Exception as exc:
            logger.exception("GetAllStatusHandler: unexpected error")
            return {"success": False, "data": [], "total": 0, "error": str(exc)}


class QueryDataHandler:
    """处理数据查询类 Query。"""

    def __init__(self, service: CattleGlobalDomainService) -> None:
        self._service = service

    async def handle_query_data(self, query: QueryDataQuery) -> dict[str, Any]:
        """执行数据查询。

        Args:
            query: 数据查询

        Returns:
            {"rows": [...], "total": int, "page": int, "page_size": int}
        """
        try:
            return await self._service.query_data(
                source_name=query.source_name,
                table_name=query.table_name,
                filters=query.filters,
                page=query.page,
                page_size=query.page_size,
                date_range=query.date_range,
            )
        except ValueError as exc:
            logger.warning("QueryDataHandler: %s", exc)
            return {"rows": [], "total": 0, "page": query.page, "page_size": query.page_size, "error": str(exc)}
        except Exception as exc:
            logger.exception("QueryDataHandler: unexpected error")
            return {"rows": [], "total": 0, "page": query.page, "page_size": query.page_size, "error": str(exc)}

    async def handle_get_schema(self, query: GetTableSchemaQuery) -> dict[str, Any]:
        """获取表结构。

        Args:
            query: 表结构查询

        Returns:
            {"columns": [...], "row_count": int}
        """
        try:
            return await self._service.get_table_schema(
                source_name=query.source_name,
                table_name=query.table_name,
            )
        except ValueError as exc:
            logger.warning("QueryDataHandler.get_schema: %s", exc)
            return {"columns": [], "row_count": 0, "error": str(exc)}
        except Exception as exc:
            logger.exception("QueryDataHandler.get_schema: unexpected error")
            return {"columns": [], "row_count": 0, "error": str(exc)}

    async def handle_list_tables(self, query: ListTablesQuery) -> dict[str, Any]:
        """列出所有表。

        Args:
            query: 表列表查询

        Returns:
            {"tables": [...], "total": int}
        """
        try:
            tables = await self._service.list_tables(source_name=query.source_name)
            return {"tables": tables, "total": len(tables)}
        except Exception as exc:
            logger.exception("QueryDataHandler.list_tables: unexpected error")
            return {"tables": [], "total": 0, "error": str(exc)}

    async def handle_get_stats(self, query: GetStatsQuery) -> dict[str, Any]:
        """获取统计概览。

        Args:
            query: 统计查询

        Returns:
            {"total_sources": int, "total_tables": int, "total_rows": int,
             "last_updated": str | None}
        """
        try:
            return await self._service.get_stats(source_name=query.source_name)
        except Exception as exc:
            logger.exception("QueryDataHandler.get_stats: unexpected error")
            return {
                "total_sources": 0,
                "total_tables": 0,
                "total_rows": 0,
                "last_updated": None,
                "error": str(exc),
            }


class StopSourceHandler:
    """处理 StopSourceCommand —— 停止正在运行的采集。"""

    def __init__(self, service: CattleGlobalDomainService) -> None:
        self._service = service

    async def handle(self, command: StopSourceCommand) -> dict[str, Any]:
        """停止采集 —— 调用领域服务的 stop_source 设置 asyncio.Event。

        Args:
            command: 停止命令

        Returns:
            {"success": bool, "message": str}
        """
        logger.info(
            "StopSourceHandler: stop requested for %s",
            command.source_name,
        )
        stopped = await self._service.stop_source(command.source_name)
        if stopped:
            return {
                "success": True,
                "message": f"Stop signal sent for {command.source_name}",
            }
        return {
            "success": False,
            "message": f"Source '{command.source_name}' is not running",
        }
