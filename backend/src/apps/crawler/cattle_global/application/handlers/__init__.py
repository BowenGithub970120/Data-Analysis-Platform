"""应用层 —— CQRS 处理器。

Handler 是命令/查询的执行者，委托给领域服务完成实际业务逻辑。
Handler 不包含业务规则，只做编排和适配。

同时提供 build_service() 工厂函数,封装 infrastructure 层依赖注入,
供 api 层使用。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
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
from backend.src.apps.crawler.cattle_global.domain.services import (
    CattleGlobalDomainService,
    _resolve_source_name,
)
from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    CrawlLogRepository,
    SqlCrawlCheckpointRepository,
    SqlDataQueryRepository,
    SqlDataSourceRepository,
    SqlFetchTaskRepository,
)

logger = logging.getLogger(__name__)


def _fire_and_forget(coro, name: str = "") -> None:
    """安全 fire-and-forget：保存 task 引用 + 异常回调防止静默失败"""
    task = asyncio.create_task(coro, name=name or "fire_and_forget")
    task.add_done_callback(_log_task_exception)


def _log_task_exception(task: asyncio.Task) -> None:
    """asyncio task 异常回调"""
    try:
        task.result()
    except asyncio.CancelledError:
        pass
    except Exception:
        logger.exception("fire_and_forget task failed: %s", task.get_name())


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 工厂函数：构建领域服务(封装 infrastructure 依赖注入)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def build_service(
    session: Session,
    ws_broadcast_fn: Any = None,
) -> CattleGlobalDomainService:
    """从 Session 构建完整的领域服务。

    注入 5 个仓储实现（DataSource / FetchTask / CrawlCheckpoint / DataQuery / CrawlLog），
    注册 WebSocket 进度回调。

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
    crawl_log_repo = CrawlLogRepository(session)

    service = CattleGlobalDomainService(
        source_repo=source_repo,
        task_repo=task_repo,
        checkpoint_repo=checkpoint_repo,
        query_repo=query_repo,
        crawl_log_repo=crawl_log_repo,
        _collector_session=session,
    )

    # 注册 WebSocket 进度推送(如果提供了回调)
    if ws_broadcast_fn is not None:

        def _ws_progress(source_name: str, status: str, message: str) -> None:
            # 映射 status → type，让前端能区分 progress/completed/error
            if status in ("completed", "done"):
                msg_type = "completed"
            elif status in ("failed", "error"):
                msg_type = "error"
            else:
                msg_type = "progress"
            asyncio.get_event_loop().create_task(
                ws_broadcast_fn(
                    {
                        "type": msg_type,
                        "sourceName": source_name,
                        "status": status,
                        "message": message,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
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
            skipped = 0
            for name, task in results.items():
                if task.status.value == "completed":
                    succeeded += 1
                elif task.status.value == "skipped":
                    # SKIPPED 独立状态：既不算成功也不算失败（审计 A1/#7）
                    skipped += 1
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
                "skipped": skipped,
                "tasks": tasks_list,
            }
        except ValueError as exc:
            logger.warning("FetchAllHandler: %s", exc)
            return {
                "success": False,
                "total": 0,
                "succeeded": 0,
                "failed": 0,
                "skipped": 0,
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
                "skipped": 0,
                "tasks": [],
                "error": str(exc),
            }

    async def handle_async(
        self,
        *,
        ws_broadcast_fn: callable | None = None,
        full_refresh: bool = False,
        source_names: list[str] | None = None,
    ) -> tuple[str, int]:
        """Fire-and-forget 模式：创建 job，启动后台任务，立即返回 (job_id, 0)。

        后台任务内部完成：
        1. 调用 source_repo.get_all() 获取数据源（避免 DB 查询阻塞 HTTP 响应）
        2. 更新 job.total 为实际数量
        3. 执行 fetch_all(progress_callback=...) 实际采集
        4. mark_completed + WebSocket 推送 all_completed

        Args:
            ws_broadcast_fn: WebSocket 广播回调，用于推送 all_completed 消息
            full_refresh: 是否全量刷新（忽略 checkpoint / fetch_state）
            source_names: 指定采集的子集数据源列表；None/空 表示全量。
                          落地 FetchAllRequest.sourceNames 契约（审计 #12）：
                          前端传非空数组时只采集这些源。

        Returns:
            (job_id, 0) — total 在后台任务中异步更新，返回 0 占位

        Raises:
            HTTPException(409): 已有采集任务正在运行
        """
        from backend.src.apps.crawler.cattle_global.application.job_manager import (
            get_job_manager,
        )

        jm = get_job_manager()

        # 并发控制：检查是否有正在运行的 job
        is_running, existing_job_id = await jm.is_any_running()
        if is_running:
            raise HTTPException(
                status_code=409,
                detail=f"已有采集任务正在运行 (job_id={existing_job_id})，请等待完成后再试",
            )

        # 创建 job（total=0 占位，后台任务中异步更新真实值）
        job = await jm.create_job(total=0, kind="fetch_all")
        job_id = job.job_id

        # 进度回调：将每个 source 的进度写入 JobManager
        def _on_progress(source_name: str, status: str, message: str) -> None:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(jm.update_source(job_id, source_name, status, message))
            except RuntimeError:
                pass

        # 后台任务 —— 创建独立 DB session 和 domain service，不依赖 HTTP 请求 scope
        async def _background_fetch() -> None:
            # 创建独立的 DB session（后台任务生命周期独立于 HTTP 请求）
            from backend.src.db.engine import SessionLocal

            bg_session = SessionLocal()
            try:
                # Step 1: 构建独立的 domain service
                bg_service = build_service(bg_session)

                # Step 2: 获取启用的数据源列表，并按 source_names 过滤（契约落地）
                sources = await bg_service._source_repo.get_all()  # noqa: SLF001
                enabled_names = [s.name for s in sources if s.enabled]
                if source_names:
                    requested = {_resolve_source_name(n) for n in source_names}
                    enabled_names = [n for n in enabled_names if n in requested]
                # 海运源：独立 shipping 模块，cattle-global 源仓库不含。
                # 全量（source_names 为空）时纳入全部海运源；指定子集时仅纳入属于海运的。
                from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors import (
                    COLLECTOR_REGISTRY as _SHIPPING_REGISTRY,
                )

                if source_names:
                    shipping_in_request = [s for s in _SHIPPING_REGISTRY if s in requested]
                    enabled_names = enabled_names + shipping_in_request
                else:
                    enabled_names = enabled_names + [s for s in _SHIPPING_REGISTRY if s not in enabled_names]
                total = len(enabled_names)

                # Step 3: 更新 job.total 为实际数量
                async with jm._lock:  # noqa: SLF001
                    job.total = total

                if total == 0:
                    await jm.mark_completed(job_id, 0, 0, 0)
                    if ws_broadcast_fn:
                        _fire_and_forget(
                            ws_broadcast_fn(
                                {
                                    "type": "all_completed",
                                    "jobId": job_id,
                                    "succeeded": 0,
                                    "failed": 0,
                                    "skipped": 0,
                                    "total": 0,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                            ),
                            name=f"ws_broadcast_empty_{job_id}",
                        )
                    return

                # Step 4: 执行实际采集
                result = await bg_service.fetch_all(
                    source_names=enabled_names,
                    full_refresh=full_refresh,
                    progress_callback=_on_progress,
                )
                succeeded = sum(1 for t in result.values() if t.status.value == "completed")
                failed = sum(1 for t in result.values() if t.status.value == "failed")
                skipped = sum(1 for t in result.values() if t.status.value == "skipped")
                await jm.mark_completed(job_id, succeeded, failed, skipped)

                # Step 5: WebSocket 推送 all_completed
                if ws_broadcast_fn:
                    try:
                        _fire_and_forget(
                            ws_broadcast_fn(
                                {
                                    "type": "all_completed",
                                    "jobId": job_id,
                                    "succeeded": succeeded,
                                    "failed": failed,
                                    "skipped": skipped,
                                    "total": total,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                            ),
                            name=f"ws_broadcast_success_{job_id}",
                        )
                    except Exception:
                        logger.exception("Failed to broadcast all_completed")
            except Exception as exc:
                logger.exception("Background fetch_all failed")
                await jm.mark_completed(job_id, 0, job.total, 0)
                if ws_broadcast_fn:
                    try:
                        _fire_and_forget(
                            ws_broadcast_fn(
                                {
                                    "type": "all_completed",
                                    "jobId": job_id,
                                    "succeeded": 0,
                                    "failed": job.total,
                                    "skipped": 0,
                                    "total": job.total,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                    "error": str(exc),
                                }
                            ),
                            name=f"ws_broadcast_error_{job_id}",
                        )
                    except Exception:
                        pass
            finally:
                bg_session.close()

        # 启动后台任务
        task = asyncio.create_task(_background_fetch(), name=f"fetch_all_{job_id}")
        job.background_task = task

        return job_id, 0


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
