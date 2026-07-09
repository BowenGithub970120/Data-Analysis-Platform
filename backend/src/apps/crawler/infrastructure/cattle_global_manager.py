"""Cattle Global 子进程管理器

单例管理器，用于管理 cattle_global 命名空间下 15 个 Python 数据更新脚本的启动/停止/监控。

DDD 模式适配（Feature Flag: CATTLE_GLOBAL_USE_DDD_MODE）：
当环境变量 CATTLE_GLOBAL_USE_DDD_MODE=true 时，fetch_source / fetch_all / get_status
等方法委托给 CattleGlobalDomainService（DDD 架构），而非 subprocess 调用。
"""

import logging
import subprocess
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ── 脚本映射表 ─────────────────────────────────────────────────────────────────

_SCRIPT_MAP: dict[str, str] = {
    "run_all": "run_all.py",
    "acquire_all": "run_all.py",
    "europe": "europe/fetch_agri.py",
    "canada": "canada/download_csv.py",
    "brazil": "brazil/fetch_trade.py",
    "new_zealand": "new_zealand/fetch_nz.py",
    "comtrade": "comtrade/fetch_trade.py",
    "australia": "australia/fetch_v2.py",
    "argentina": "argentina/download_series.py",
    "climate": "climate/fetch_climate.py",
    "drought": "climate/fetch_drought.py",
    "spei": "climate/fetch_spei.py",
    "agro_climate": "climate/fetch_agro_climate.py",
    "state_climate": "climate/fetch_state_climate.py",
    "fao": "import_fao_extra.py",
    "oecd": "oecd/fetch_outlook.py",
    "nass": "import_nass_full.py",
    "owid": "owid/fetch_owid.py",
}

# ── 工作目录 ───────────────────────────────────────────────────────────────────

_CATTLE_GLOBAL_CWD = str(Path("C:/Users/Scarcity/Desktop/cattle_global/src").resolve())

# ── 单例 ───────────────────────────────────────────────────────────────────────

_instance: "CattleGlobalManager | None" = None
_instance_lock = threading.Lock()


def get_cattle_global_manager() -> "CattleGlobalManager":
    """获取 CattleGlobalManager 单例（线程安全）"""
    global _instance
    if _instance is None:
        with _instance_lock:
            if _instance is None:
                _instance = CattleGlobalManager()
    return _instance


class CattleGlobalManager:
    """Cattle Global 脚本子进程管理器（单例）

    管理 17 个数据更新脚本的生命周期：
    - 启动/停止脚本（支持 run_all 批量运行）
    - 实时日志采集（每脚本 500 行缓冲）
    - 状态查询（running, last_run, last_duration, last_result, pid, start_error）

    DDD 模式（CATTLE_GLOBAL_USE_DDD_MODE=true）：
    - fetch_source_ddd(source_name) → 通过领域服务执行采集
    - fetch_all_ddd(source_names) → 批量采集
    - get_status_ddd(source_name) → 领域服务状态查询
    - get_all_status_ddd() → 所有数据源状态

    Attributes:
        _status: 每个脚本的状态字典
        _logs: 每个脚本的日志环形缓冲 (deque, maxlen=500)
        _locks: 每个脚本的互斥锁
        _processes: 运行中的子进程引用
        _run_all_active: run_all 全局互斥标志
        _run_all_lock: run_all 互斥锁
        _ddd_service: DDD 领域服务实例（懒加载）
    """

    def __init__(self) -> None:
        self._status: dict[str, dict] = {}
        self._logs: dict[str, deque[str]] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._processes: dict[str, subprocess.Popen] = {}
        self._run_all_active: bool = False
        self._run_all_lock: threading.Lock = threading.Lock()

        # DDD 模式（懒加载）
        self._ddd_service: Any = None
        self._ddd_service_lock: threading.Lock = threading.Lock()

        # 初始化所有脚本的默认状态和锁
        for script_key in _SCRIPT_MAP:
            self._status[script_key] = {
                "running": False,
                "last_run": None,
                "last_duration": None,
                "last_result": None,
                "pid": None,
                "start_error": None,
            }
            self._logs[script_key] = deque(maxlen=500)
            self._locks[script_key] = threading.Lock()

    # ━━━ DDD 模式判定 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @property
    def _use_ddd(self) -> bool:
        """是否启用 DDD 模式（Feature Flag）。"""
        from backend.core.config import settings

        return settings.CATTLE_GLOBAL_USE_DDD_MODE

    # ━━━ 公开 API ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def start(self, script_key: str) -> tuple[bool, str]:
        """启动指定脚本（线程安全）

        Args:
            script_key: 脚本标识（如 "run_all", "europe", "climate" 等）

        Returns:
            (success, message) — 是否成功启动及原因
        """
        if script_key not in _SCRIPT_MAP:
            return False, f"未知脚本: {script_key}"

        # run_all 互斥：run_all 运行时禁止启动单脚本
        if script_key != "run_all" and self._run_all_active:
            return False, "run_all 正在运行，禁止启动单脚本"

        # 同源互斥
        lock = self._locks[script_key]
        if not lock.acquire(blocking=False):
            return False, "已在运行中"

        if script_key == "run_all":
            # 检查是否有任何脚本正在运行
            for key, st in self._status.items():
                if key != "run_all" and st.get("running"):
                    lock.release()
                    return False, f"脚本 {key} 正在运行，无法启动 run_all"
            with self._run_all_lock:
                self._run_all_active = True

        # 标记为运行中
        self._status[script_key]["running"] = True
        self._status[script_key]["start_error"] = None

        # 后台线程执行
        t = threading.Thread(
            target=self._run_script,
            args=(script_key, lock),
            daemon=True,
        )
        t.start()

        logger.info("CattleGlobalManager: 启动脚本 %s", script_key)
        return True, "已启动"

    def stop(self, script_key: str) -> tuple[bool, str]:
        """停止指定脚本

        终止子进程，等待 5 秒后强制 kill，释放互斥锁。

        Args:
            script_key: 脚本标识

        Returns:
            (success, message)
        """
        if script_key not in _SCRIPT_MAP:
            return False, f"未知脚本: {script_key}"

        self._status[script_key]["running"] = False

        proc = self._processes.get(script_key)
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

        # 释放锁
        lock = self._locks.get(script_key)
        if lock is not None and lock.locked():
            try:
                lock.release()
            except RuntimeError:
                pass

        if script_key == "run_all":
            with self._run_all_lock:
                self._run_all_active = False

        logger.info("CattleGlobalManager: 停止脚本 %s", script_key)
        return True, f"{script_key} 已停止"

    def get_status(self, script_key: str) -> dict | None:
        """获取指定脚本状态

        Args:
            script_key: 脚本标识

        Returns:
            状态字典或 None（未知脚本）
        """
        if script_key not in _SCRIPT_MAP:
            return None
        return dict(self._status[script_key])

    def get_all_status(self) -> dict[str, dict]:
        """获取所有脚本状态

        Returns:
            {script_key: status_dict, ...}
        """
        return {key: dict(st) for key, st in self._status.items()}

    def get_logs(self, script_key: str, limit: int = 200) -> list[str]:
        """获取指定脚本日志

        Args:
            script_key: 脚本标识
            limit: 返回最近 N 条日志（默认 200）

        Returns:
            日志行列表（最新的在末尾）
        """
        if script_key not in _SCRIPT_MAP:
            return []
        logs = self._logs[script_key]
        return list(logs)[-limit:]

    def clear_logs(self, script_key: str) -> None:
        """清空指定脚本日志缓冲

        Args:
            script_key: 脚本标识
        """
        if script_key not in _SCRIPT_MAP:
            return
        self._logs[script_key].clear()

    # ━━━ DDD 模式 API ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _init_ddd_service(self) -> Any:
        """懒加载初始化 DDD 领域服务。

        在首次 DDD API 调用时创建，避免在 import 时触发数据库连接。

        Returns:
            CattleGlobalDomainService 实例
        """
        if self._ddd_service is not None:
            return self._ddd_service

        with self._ddd_service_lock:
            if self._ddd_service is not None:
                return self._ddd_service

            from backend.db.engine import SessionLocal
            from backend.src.apps.crawler.cattle_global.domain.services import CattleGlobalDomainService
            from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
                SqlCrawlCheckpointRepository,
                SqlDataQueryRepository,
                SqlDataSourceRepository,
                SqlFetchTaskRepository,
            )

            session = SessionLocal()
            self._ddd_service = CattleGlobalDomainService(
                session=session,
                source_repo=SqlDataSourceRepository(session),
                task_repo=SqlFetchTaskRepository(session),
                checkpoint_repo=SqlCrawlCheckpointRepository(session),
                query_repo=SqlDataQueryRepository(session),
            )
            logger.info("CattleGlobalManager: DDD domain service initialized")
            return self._ddd_service

    async def fetch_source_ddd(self, source_name: str) -> dict[str, Any]:
        """DDD 模式：采集单个数据源。

        Args:
            source_name: 数据源名称（如 'argentina'）

        Returns:
            {"success": bool, "task_id": str, "source_name": str,
             "status": str, "rows_fetched": int, "error": str | None}
        """
        from backend.src.apps.crawler.cattle_global.application.commands import FetchSourceCommand
        from backend.src.apps.crawler.cattle_global.application.handlers import FetchSourceHandler

        service = self._init_ddd_service()
        handler = FetchSourceHandler(service)
        return await handler.handle(FetchSourceCommand(source_name=source_name))

    async def fetch_all_ddd(self, source_names: list[str] | None = None) -> dict[str, Any]:
        """DDD 模式：批量采集数据源。

        Args:
            source_names: 数据源名称列表，None 表示全部

        Returns:
            {"success": bool, "total": int, "succeeded": int, "failed": int,
             "tasks": [...]}
        """
        from backend.src.apps.crawler.cattle_global.application.commands import FetchAllCommand
        from backend.src.apps.crawler.cattle_global.application.handlers import FetchAllHandler

        service = self._init_ddd_service()
        handler = FetchAllHandler(service)
        return await handler.handle(FetchAllCommand(source_names=source_names or []))

    async def get_status_ddd(self, source_name: str) -> dict[str, Any]:
        """DDD 模式：查询单个数据源状态。

        Args:
            source_name: 数据源名称

        Returns:
            数据源状态字典
        """
        from backend.src.apps.crawler.cattle_global.application.handlers import GetSourceStatusHandler
        from backend.src.apps.crawler.cattle_global.application.queries import GetSourceStatusQuery

        service = self._init_ddd_service()
        handler = GetSourceStatusHandler(service)
        return await handler.handle(GetSourceStatusQuery(source_name=source_name))

    async def get_all_status_ddd(self) -> dict[str, Any]:
        """DDD 模式：查询所有数据源状态。

        Returns:
            {"success": bool, "data": [...], "total": int}
        """
        from backend.src.apps.crawler.cattle_global.application.handlers import GetAllStatusHandler
        from backend.src.apps.crawler.cattle_global.application.queries import GetAllStatusQuery

        service = self._init_ddd_service()
        handler = GetAllStatusHandler(service)
        return await handler.handle(GetAllStatusQuery())

    async def query_data_ddd(
        self,
        source_name: str,
        table_name: str,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """DDD 模式：分页查询数据。

        Args:
            source_name: 数据源名称
            table_name: 表名
            filters: 列过滤条件
            page: 页码
            page_size: 每页条数

        Returns:
            {"rows": [...], "total": int, "page": int, "page_size": int}
        """
        from backend.src.apps.crawler.cattle_global.application.handlers import QueryDataHandler
        from backend.src.apps.crawler.cattle_global.application.queries import QueryDataQuery

        service = self._init_ddd_service()
        handler = QueryDataHandler(service)
        return await handler.handle_query_data(
            QueryDataQuery(
                source_name=source_name,
                table_name=table_name,
                filters=filters,
                page=page,
                page_size=page_size,
            )
        )

    async def get_stats_ddd(self, source_name: str | None = None) -> dict[str, Any]:
        """DDD 模式：获取数据统计概览。

        Args:
            source_name: 可选数据源过滤

        Returns:
            {"total_sources": int, "total_tables": int, "total_rows": int,
             "last_updated": str | None}
        """
        from backend.src.apps.crawler.cattle_global.application.handlers import QueryDataHandler
        from backend.src.apps.crawler.cattle_global.application.queries import GetStatsQuery

        service = self._init_ddd_service()
        handler = QueryDataHandler(service)
        return await handler.handle_get_stats(GetStatsQuery(source_name=source_name))

    # ── 内部实现 ────────────────────────────────────────────────────────────

    def _run_script(self, script_key: str, lock: threading.Lock) -> None:
        """在后台线程中执行脚本（内部方法）

        构建 subprocess.Popen 命令，逐行采集 stdout 日志，
        记录运行结果到 _status。

        Args:
            script_key: 脚本标识
            lock: 该脚本的互斥锁（由调用方传入）
        """
        start_time = time.time()
        script_rel = _SCRIPT_MAP[script_key]

        cmd = ["python", script_rel]

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=_CATTLE_GLOBAL_CWD,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self._processes[script_key] = proc
            self._status[script_key]["pid"] = proc.pid

            # 逐行读取 stdout 并追加到日志缓冲
            for line in proc.stdout:
                line = line.rstrip("\n\r")
                self._append_log(script_key, line)

            proc.wait()
            self._status[script_key]["last_result"] = {"returncode": proc.returncode}
        except Exception as exc:
            logger.exception("CattleGlobalManager: 脚本 %s 执行异常", script_key)
            self._status[script_key]["last_result"] = {"returncode": -1, "error": str(exc)}
            self._status[script_key]["start_error"] = str(exc)
        finally:
            elapsed = time.time() - start_time
            self._status[script_key]["running"] = False
            self._status[script_key]["last_run"] = datetime.now(timezone.utc).isoformat()
            self._status[script_key]["last_duration"] = round(elapsed, 2)
            self._status[script_key]["pid"] = None

            if script_key == "run_all":
                with self._run_all_lock:
                    self._run_all_active = False

            try:
                lock.release()
            except RuntimeError:
                pass

    def _append_log(self, script_key: str, line: str) -> None:
        """向日志缓冲追加一行（线程安全，内部使用）"""
        self._logs[script_key].append(line)
