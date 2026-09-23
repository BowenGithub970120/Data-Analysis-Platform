"""领域服务 —— 协调领域对象、仓储接口与采集器，实现核心业务用例。

CattleGlobalDomainService 是 Cattle Global DDD 模式的业务编排中心：
- fetch_source: 对单个数据源执行采集
- fetch_all: 对所有数据源并行采集
- get_source_status: 查询单个数据源状态
- get_all_status: 查询所有数据源状态
- query_data: 查询已采集的数据
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import date, datetime, timezone
from typing import TYPE_CHECKING, Any

from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.domain.entities import (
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
from backend.src.db.models.crawl_log import CrawlStatus
from backend.src.shared.core.config import settings

if TYPE_CHECKING:
    from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)

# ── 前端 key → 实际采集器 source_name 映射 ────────────────────────────────────
# 前端 CATTLE_GLOBAL_CARDS 中有些 key（如 drought/spei/agro_climate/state_climate）
# 在后端共用一个 ClimateCollector，需要做 key 映射。
_SOURCE_NAME_ALIAS: dict[str, str] = {
    "drought": "climate",
    "spei": "climate",
    "agro_climate": "climate",
    "state_climate": "climate",
    "nass": "usa",
    "acquire_all": "run_all",
    "run_all": "run_all",
    # 2026-08-24 治理：JapanCollector（Comtrade 快照）停用，旧 key 路由到 e-Stat 采集器
    "japan": "japan_estat",
}

# 进程级共享的 per-DB asyncio.Lock。
# ⚠️ 必须模块级共享（而不是每个 service 实例一份）：build_service() 每次 HTTP 请求都会
# 新建一个 CattleGlobalDomainService 实例，若锁挂在 self._db_locks 上，多实例并发写同一源 DB
# 时互不知晓（单源 fetch 与 fetch-all 后台任务各持一把锁），会重新引入 SQLITE_BUSY /
# 并发写坏同一库的问题（审计 #11）。模块级字典保证同一进程内所有 service 实例共享同一把锁。
_DB_LOCKS: dict[str, asyncio.Lock] = {}


def _resolve_source_name(raw_name: str) -> str:
    """将前端 key 解析为实际的 COLLECTOR_REGISTRY 数据源名称。"""
    return _SOURCE_NAME_ALIAS.get(raw_name, raw_name)


def _isoformat(value: Any) -> str | None:
    """将值规范化为 ISO 字符串。

    兼容 datetime / str / None 三种输入：
    - datetime / date: 调用其 ``isoformat()`` 方法
    - str:  原样返回（DB 中 DATETIME 字段实际以 ISO 字符串返回）
    - None: 返回 None
    """
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, str):
        return value
    return None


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
        # 并发控制：按 source_db_path 分组，同 DB 内串行（防止 SQLITE_BUSY），不同 DB 间并行。
        # 锁存放在模块级 _DB_LOCKS（进程内共享），避免多 service 实例各持一把锁并发写同一库。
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

    # ━━━ 并发控制 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _get_semaphore(self, source_name: str) -> asyncio.Lock:
        """获取 source_name 对应源 DB 的锁，确保同一 DB 内的采集器串行执行。

        多个采集器共享同一个源 DB 文件（如 cattle_usa.db），并行写入会导致
        SQLITE_BUSY 写锁冲突。用 asyncio.Lock 按真实 DB 路径分组，同 DB 内串行，
        不同 DB 间并行。

        注意：DB 路径必须从 settings.DB_PATHS 解析（source_name → Path 映射，
        与 SqlDataQueryRepository.get_db_path() / BaseCollector 保持一致）。
        不能使用 _SOURCE_META —— 它只有 country/source_type/source_dir 三个字段，
        没有 db_path，会让所有源退化为共享 "unknown" 锁，导致 fetch-all 完全串行。
        """
        db_path = str(settings.DB_PATHS.get(source_name, "unknown"))

        if db_path not in _DB_LOCKS:
            _DB_LOCKS[db_path] = asyncio.Lock()

        return _DB_LOCKS[db_path]

    async def _write_crawl_log(
        self,
        source_name: str,
        status: CrawlStatus,
        *,
        rows_inserted: int = 0,
        error_message: str | None = None,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
        duration_ms: int | None = None,
    ) -> None:
        """写入一条采集日志（写日志失败不影响采集结果）。

        domain service 不注入 CrawlLogRepository，这里延迟构造
        CrawlLogRepository(self._session)，在采集完成/失败/跳过时调用，
        供前端日志面板与健康检查读取。所有异常都被吞掉并降级为 warning。
        """
        try:
            from backend.src.apps.crawler.cattle_global.infrastructure.repositories.crawl_log_repository import (
                CrawlLogRepository,
            )

            # 由起止时间推算耗时（毫秒），未显式传入时
            if duration_ms is None and started_at is not None and completed_at is not None:
                duration_ms = max(0, int((completed_at - started_at).total_seconds() * 1000))

            if status == CrawlStatus.FAILED:
                level = "ERROR"
            elif status == CrawlStatus.SKIPPED:
                level = "WARN"
            else:
                level = "INFO"

            repo = CrawlLogRepository(self._session)
            await repo.save_log(
                source_name=source_name,
                table_name="all",
                status=status,
                rows_inserted=rows_inserted,
                error_message=error_message,
                started_at=started_at,
                completed_at=completed_at or datetime.now(timezone.utc),
                level=level,
                duration_ms=duration_ms,
            )
        except Exception:
            logger.warning("Failed to write crawl log for %s", source_name, exc_info=True)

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
        # 全量采集 key 返回所有源的状态概览
        resolved_name = _resolve_source_name(source_name)
        if resolved_name in ("run_all", "acquire_all"):
            all_statuses = await self._source_repo.get_all_status()
            return {
                "source_name": source_name,
                "display_name": "All Sources" if source_name == "run_all" else "Acquire All",
                "status": "idle",
                "last_run": None,
                "next_run": None,
                "sources_count": len(all_statuses),
            }

        ds = await self._source_repo.get_by_name(resolved_name)
        if ds is None:
            raise ValueError(f"Unknown data source: {source_name}")

        # 获取 checkpoint 列表（使用 resolved_name，确保别名源如 drought/spei 也能查到）
        checkpoints = await self._checkpoint_repo.list_by_source(resolved_name)

        # 获取表统计（使用 resolved_name，同上）
        tables = await self._query_repo.list_tables(source_name=resolved_name)
        total_rows = sum(t["row_count"] for t in tables)

        return {
            "source": ds.name,
            "country": ds.country,
            "source_type": ds.source_type.value,
            "enabled": ds.enabled,
            "last_fetched": _isoformat(ds.last_fetched),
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
        """查询所有数据源的状态。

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
                results.append(
                    {
                        "source": ds.name,
                        "country": ds.country,
                        "source_type": ds.source_type.value,
                        "enabled": ds.enabled,
                        "last_fetched": _isoformat(ds.last_fetched),
                        "table_count": 0,
                        "total_rows": 0,
                        "status": "error",
                        "error": str(exc),
                        "tables": [],
                    }
                )
        return results

    # ━━━ 数据采集 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def fetch_source(self, source_name: str, *, full_refresh: bool = False) -> FetchTask:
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
        # 解析别名（如 drought→climate、spei→climate）
        resolved_name = _resolve_source_name(source_name)

        # 全量采集 key 委托给 fetch_all
        if resolved_name in ("run_all", "acquire_all"):
            return await self.fetch_all()

        # 验证数据源
        ds = await self._source_repo.get_by_name(resolved_name)
        if ds is None:
            raise ValueError(
                f"Unknown data source: {source_name}"
                + (f" (resolved to {resolved_name})" if resolved_name != source_name else "")
            )

        if not ds.enabled:
            raise ValueError(f"Data source '{resolved_name}' is disabled")

        # 获取采集器类（延迟导入，避免 domain → infrastructure 模块级依赖）
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors import COLLECTOR_REGISTRY

        collector_cls = COLLECTOR_REGISTRY.get(resolved_name)
        if collector_cls is None:
            raise ValueError(f"No collector registered for source: {resolved_name}")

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

        # ━━ 智能调度：检查是否到达更新窗口 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        collector: BaseCollector = collector_cls(self._session)
        should_run, reason = collector.should_collect()
        if not should_run and not full_refresh:
            logger.info("fetch_source %s: skipped — %s", source_name, reason)
            # SKIPPED 是独立状态：不算成功也不算失败（审计 A1/#7）。
            # 旧实现 task.complete(rows_fetched=0) 会把 SKIPPED 计为 COMPLETED，
            # 导致 japan_estat monthly:15 非更新窗口源污染"成功数"。
            task.skip(reason)
            await self._task_repo.save(task)
            self._notify_progress(source_name, "skipped", f"{source_name}: {reason}")
            await self._write_crawl_log(
                source_name,
                CrawlStatus.SKIPPED,
                rows_inserted=0,
                error_message=reason,
                started_at=task.started_at,
                completed_at=task.completed_at,
            )
            self._stop_events.pop(source_name, None)
            return task
        elif not should_run:
            logger.info(
                "fetch_source %s: would skip (%s) but full_refresh=True, forcing",
                source_name,
                reason,
            )

        self._notify_progress(source_name, "running", f"Starting fetch for {source_name}")

        # 执行采集
        try:
            result: FetchResult = await collector.collect(full_refresh=full_refresh, stop_event=stop_event)

            if result.success:
                task.complete(rows_fetched=result.rows_inserted)
                await self._task_repo.save(task)

                # 更新数据源状态
                ds.mark_fetched(table_count=1)
                await self._source_repo.save(ds)

                await self._write_crawl_log(
                    source_name,
                    CrawlStatus.SUCCESS,
                    rows_inserted=result.rows_inserted,
                    error_message=None,
                    started_at=task.started_at,
                    completed_at=task.completed_at,
                )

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
            else:
                # 采集执行了但返回失败（如超时、外部 API 不可达）
                task.fail(result.error_message or "External fetch failed")
                await self._task_repo.save(task)

                await self._write_crawl_log(
                    source_name,
                    CrawlStatus.FAILED,
                    rows_inserted=result.rows_inserted,
                    error_message=result.error_message or "External fetch failed",
                    started_at=task.started_at,
                    completed_at=task.completed_at,
                )

                self._notify_progress(
                    source_name,
                    "failed",
                    f"{source_name}: {result.error_message or 'External fetch failed'}",
                )

                logger.warning(
                    "Fetch partial/failed for %s: success=%s, inserted=%d, errors=%d, msg=%s",
                    source_name,
                    result.success,
                    result.rows_inserted,
                    result.rows_errors,
                    result.error_message,
                )

        except Exception as exc:
            logger.exception("Fetch failed for %s", source_name)
            task.fail(str(exc))
            await self._task_repo.save(task)

            await self._write_crawl_log(
                source_name,
                CrawlStatus.FAILED,
                rows_inserted=0,
                error_message=str(exc),
                started_at=task.started_at,
                completed_at=task.completed_at,
            )

            self._notify_progress(source_name, "failed", f"{source_name}: {exc}")

        finally:
            self._stop_events.pop(source_name, None)

        return task

    async def fetch_source_guarded(
        self,
        source_name: str,
        *,
        full_refresh: bool = False,
    ) -> FetchTask:
        """单源采集（带 per-DB 锁）——供 POST /fetch/{source} 单源路径使用。

        审计 #11：单源 fetch 之前不取 DB 锁，可能与 fetch-all 后台任务并发写同一源 DB。
        这里复用 _get_semaphore(source_name) 按源 DB 路径加锁（进程内共享），
        与 fetch_all 的 _fetch_one 锁一致，保证同 DB 内串行、不同 DB 间并行。

        注意：fetch_all 的 _fetch_one 内部已取锁，不能在 fetch_source 里再取
        （否则 _fetch_one 会重复获取同一把锁而死锁），故单独提供本方法。
        """
        async with self._get_semaphore(source_name):
            return await self.fetch_source(source_name, full_refresh=full_refresh)

    async def _fetch_shipping_source(self, source_name: str, *, full_refresh: bool = False) -> FetchTask:
        """采集单个海运数据源（独立 shipping 模块）。

        海运 collector 构造无参，内部自行打开 shipping_freight.db，
        因此不走 cattle-global 的 fetch_source（其依赖 cattle_global 源仓库与任务仓储）。

        Returns:
            采集任务实体（FetchTask），状态为 COMPLETED / FAILED。
        """
        from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors import (
            COLLECTOR_REGISTRY as _SHIPPING_REGISTRY,
        )

        task = FetchTask(
            task_id=f"{source_name}:{uuid.uuid4().hex[:12]}",
            source_name=source_name,
            status=FetchStatus.PENDING,
        )
        task.start()
        try:
            if source_name not in _SHIPPING_REGISTRY:
                raise ValueError(f"未注册的海运采集器: {source_name}")
            collector = _SHIPPING_REGISTRY[source_name]()
            result = await collector._fetch_external(full_refresh=full_refresh)
            if result.success:
                task.complete(rows_fetched=result.rows_inserted)
                logger.info("shipping fetch %s done: %d rows", source_name, result.rows_inserted)
            else:
                task.fail(error_message=f"采集失败: {result.rows_errors} 条错误")
                logger.warning("shipping fetch %s failed: %d errors", source_name, result.rows_errors)
        except Exception as exc:
            logger.exception("shipping fetch_source %s raised", source_name)
            task.fail(str(exc))
        return task

    async def fetch_all(
        self,
        source_names: list[str] | None = None,
        *,
        full_refresh: bool = False,
        progress_callback: callable | None = None,
    ) -> dict[str, FetchTask]:
        """对所有（或指定）数据源并行采集。

        并发控制由 _fetch_one 内的 _get_semaphore(name) 完成：按源 DB 文件路径
        加 asyncio.Lock，同 DB 内串行（防止 SQLITE_BUSY），不同 DB 间并行。

        Args:
            source_names: 要采集的数据源名称列表，None 表示全部
            full_refresh: 是否全量刷新（忽略 checkpoint）
            progress_callback: 可选进度回调，签名 (source_name, status, message) -> None
                用于 fire-and-forget 模式向 JobManager 报告进度

        Returns:
            {source_name: FetchTask, ...}
        """
        if source_names is None:
            sources = await self._source_repo.get_all()
            source_names = [s.name for s in sources if s.enabled]
            # 海运源：独立 shipping 模块，cattle-global 源仓库不含。
            # 全量采集时一并纳入（遗留问题修复：一键全量也抓海运）。
            from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors import (
                COLLECTOR_REGISTRY as _SHIPPING_REGISTRY,
            )

            source_names = source_names + [s for s in _SHIPPING_REGISTRY if s not in source_names]

        if not source_names:
            raise ValueError("No enabled data sources to fetch")

        logger.info("Starting fetch_all for %d sources: %s", len(source_names), source_names)

        async def _fetch_one(name: str) -> FetchTask:
            """单数据源采集（锁内执行）。

            并发控制：_get_semaphore(name) 已按源 DB 文件路径返回 asyncio.Lock
            （同 DB 内串行，防止 SQLITE_BUSY），这里只需一层锁。
            不能在内层再取同一把 DB 锁 —— 那会造成同一把锁的重复获取（死锁）。
            """
            async with self._get_semaphore(name):
                if progress_callback:
                    try:
                        progress_callback(name, "running", f"Starting {name}")
                    except Exception:
                        logger.warning("Progress callback (running) failed for %s", name, exc_info=True)
                # 海运源：独立 shipping 模块，collector 自带 shipping_freight.db 连接，
                # 不走 cattle-global fetch_source（其依赖 cattle_global 源仓库）。
                from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors import (
                    COLLECTOR_REGISTRY as _SHIPPING_REGISTRY,
                )

                if name in _SHIPPING_REGISTRY:
                    task = await self._fetch_shipping_source(name, full_refresh=full_refresh)
                else:
                    task = await self.fetch_source(name, full_refresh=full_refresh)
            if progress_callback:
                status = "completed" if task.status == FetchStatus.COMPLETED else "failed"
                msg = task.error_message or f"OK: {task.rows_fetched} rows"
                try:
                    progress_callback(name, status, msg)
                except Exception:
                    logger.warning("Progress callback (status) failed for %s", name, exc_info=True)
            return task

        # 并行执行，但不使用 asyncio.gather 直接 await（允许部分失败）
        tasks_map: dict[str, asyncio.Task[FetchTask]] = {}
        for name in source_names:
            tasks_map[name] = asyncio.create_task(_fetch_one(name), name=f"fetch_{name}")

        results: dict[str, FetchTask] = {}
        for name, task in tasks_map.items():
            try:
                results[name] = await task
            except Exception as exc:
                logger.exception("fetch_all: %s failed with exception", name)
                if progress_callback:
                    try:
                        progress_callback(name, "failed", str(exc))
                    except Exception:
                        logger.warning("Progress callback (failed) failed for %s", name, exc_info=True)
                # 创建一个失败的 FetchTask
                failed_task = FetchTask(
                    task_id=f"{name}:error:{uuid.uuid4().hex[:8]}",
                    source_name=name,
                    status=FetchStatus.FAILED,
                    error_message=str(exc),
                )
                failed_task.start()
                failed_task.fail(str(exc))
                await self._write_crawl_log(
                    name,
                    CrawlStatus.FAILED,
                    rows_inserted=0,
                    error_message=str(exc),
                    started_at=failed_task.started_at,
                    completed_at=failed_task.completed_at,
                )
                results[name] = failed_task

        succeeded = sum(1 for t in results.values() if t.status == FetchStatus.COMPLETED)
        failed = sum(1 for t in results.values() if t.status == FetchStatus.FAILED)
        skipped = sum(1 for t in results.values() if t.status == FetchStatus.SKIPPED)
        logger.info(
            "fetch_all done: %d succeeded, %d failed, %d skipped",
            succeeded,
            failed,
            skipped,
        )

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
        date_range: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """分页查询指定数据源表的数据。

        Args:
            source_name: 数据源名称
            table_name: 表名
            filters: 列过滤条件
            page: 页码
            page_size: 每页条数
            date_range: 日期范围过滤 {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}

        Returns:
            {"rows": [...], "total": int, "page": int, "page_size": int}
        """
        return await self._query_repo.query_table(
            source_name=source_name,
            table_name=table_name,
            filters=filters,
            page=page,
            page_size=page_size,
            date_range=date_range,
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


def _get_cp_last_fetched(checkpoints: list[Any], table_name: str) -> str | None:
    """从 checkpoint 列表中查找指定表的最后采集时间。"""
    for cp in checkpoints:
        if cp.table_name == table_name and cp.last_fetched:
            return _isoformat(cp.last_fetched)
    return None
