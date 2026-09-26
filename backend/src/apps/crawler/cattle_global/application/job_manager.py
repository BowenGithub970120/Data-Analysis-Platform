"""Job 状态管理器 —— fire-and-forget 模式的任务状态跟踪（内存 + SQLite 持久化）。

为"一键采集全部"端点提供异步任务的生命周期管理：
- 创建 job → 实时更新各 source 进度 → 标记完成
- 线程安全：asyncio.Lock 保护所有字典操作
- 持久化：SQLite 存储 job 状态，服务重启后可恢复
- 单例：get_job_manager() 提供全局唯一实例
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from backend.src.shared.core.executors import job_to_thread
from backend.src.shared.core.paths import PROJECT_ROOT

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据类
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@dataclass
class SourceProgress:
    """单个数据源的采集进度。"""

    source_name: str
    status: str  # "running" | "completed" | "failed"
    message: str = ""
    timestamp: str = ""


@dataclass
class JobState:
    """一个 fetch-all job 的完整状态。

    Fields:
        job_id: 12 位十六进制唯一标识
        status: "running" | "completed"
        total: 计划采集的数据源总数
        succeeded: 已成功的数据源数
        failed: 已失败的数据源数
        completed: 已完成（成功+失败）的数据源数
        started_at: ISO 8601 开始时间
        completed_at: ISO 8601 完成时间
        sources: source_name → SourceProgress 映射
        background_task: 关联的 asyncio.Task 引用（用于取消等操作）
    """

    job_id: str
    status: str  # "running" | "completed"
    total: int
    succeeded: int = 0
    failed: int = 0
    skipped: int = 0
    completed: int = 0
    started_at: str = ""
    completed_at: str = ""
    sources: dict[str, SourceProgress] = field(default_factory=dict)
    background_task: asyncio.Task | None = None
    # 作业类型："fetch_all" | "fetch_single"。用于互斥判定：
    # fetch-all 运行中时，单源 fetch 返回 409（审计 #11 全局互斥）。
    kind: str = "fetch_all"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# JobManager 单例
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class JobManager:
    """管理 fetch-all job 的生命周期。单例模式，内存存储。

    所有对 _jobs 字典的读写操作都通过 asyncio.Lock 保护，确保在
    多个协程并发更新 job 状态时不会出现竞态条件。

    Usage::

        mgr = get_job_manager()
        job = await mgr.create_job(total=5)
        # ... 启动后台任务，设置 job.background_task ...
        await mgr.update_source(job.job_id, "brazil", "completed", "")
        await mgr.mark_completed(job.job_id, succeeded=4, failed=1)
    """

    def __init__(self) -> None:
        self._jobs: dict[str, JobState] = {}
        self._lock = asyncio.Lock()
        # SQLite 持久化路径: data/cattle_global_jobs.db（相对于项目根目录）
        # parents[6]: 本文件位于 backend/src/apps/crawler/cattle_global/application/
        _project_root = PROJECT_ROOT
        _data_dir = _project_root / "data"
        _data_dir.mkdir(parents=True, exist_ok=True)
        self._db_path = str(_data_dir / "cattle_global_jobs.db")
        # 同步初始化：SQLite 建表 + 加载已有 jobs
        self._init_db()
        self._load_jobs()

    # ── SQLite 持久化 ──────────────────────────────────────────────────────

    def _init_db(self) -> None:
        """创建 jobs 表（同步调用，仅在 __init__ 中使用）。"""
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL DEFAULT 'running',
                    total INTEGER NOT NULL DEFAULT 0,
                    succeeded INTEGER NOT NULL DEFAULT 0,
                    failed INTEGER NOT NULL DEFAULT 0,
                    completed INTEGER NOT NULL DEFAULT 0,
                    started_at TEXT,
                    completed_at TEXT,
                    sources_json TEXT DEFAULT '{}'
                )
            """)
            conn.commit()

    def _load_jobs(self) -> None:
        """从 SQLite 恢复所有 jobs 到内存（同步调用，仅在 __init__ 中使用）。

        ``status='running'`` 的 job 在重启后没有关联的 ``background_task``
        （asyncio.Task 不可序列化），因此无法继续执行，需标记为 interrupted。
        """
        try:
            with sqlite3.connect(self._db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("SELECT * FROM jobs").fetchall()
            interrupted_job_ids: list[str] = []
            for row in rows:
                job_id = row["job_id"]
                status = row["status"]
                sources_raw = json.loads(row["sources_json"] or "{}")
                sources: dict[str, SourceProgress] = {}
                for sn, sd in sources_raw.items():
                    sources[sn] = SourceProgress(
                        source_name=sd.get("source_name", sn),
                        status=sd.get("status", "running"),
                        message=sd.get("message", ""),
                        timestamp=sd.get("timestamp", ""),
                    )
                # 重启后 running 状态的 job 无法恢复后台任务，标记为 interrupted
                if status == "running":
                    logger.warning(
                        "Job %s was running before restart, marking as interrupted",
                        job_id,
                    )
                    status = "interrupted"
                    interrupted_job_ids.append(job_id)
                job = JobState(
                    job_id=job_id,
                    status=status,
                    total=row["total"],
                    succeeded=row["succeeded"],
                    failed=row["failed"],
                    completed=row["completed"],
                    started_at=row["started_at"] or "",
                    completed_at=row["completed_at"] or "",
                    sources=sources,
                )
                # skipped 未单独持久化列，从 sources 各源状态推导（SKIPPED 独立状态）
                job.skipped = sum(1 for s in sources.values() if s.status == "skipped")
                self._jobs[job_id] = job
            # 将 interrupted job 的状态写回 SQLite
            if interrupted_job_ids:
                with sqlite3.connect(self._db_path) as conn:
                    conn.executemany(
                        "UPDATE jobs SET status = 'interrupted' WHERE job_id = ?",
                        [(jid,) for jid in interrupted_job_ids],
                    )
                    conn.commit()
                logger.info(
                    "Interrupted %d running job(s): %s",
                    len(interrupted_job_ids),
                    ", ".join(interrupted_job_ids),
                )
            if self._jobs:
                logger.info("Loaded %d jobs from %s", len(self._jobs), self._db_path)
        except Exception:
            logger.exception("Failed to load jobs from %s", self._db_path)

    async def _save_job(self, job: JobState) -> None:
        """将 job 状态持久化到 SQLite（用 asyncio.to_thread 包装同步 I/O）。"""

        def _do_save() -> None:
            sources_dict: dict[str, dict[str, str]] = {}
            for sn, sp in job.sources.items():
                sources_dict[sn] = {
                    "source_name": sp.source_name,
                    "status": sp.status,
                    "message": sp.message,
                    "timestamp": sp.timestamp,
                }
            with sqlite3.connect(self._db_path) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO jobs
                        (job_id, status, total, succeeded, failed, completed,
                         started_at, completed_at, sources_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job.job_id,
                        job.status,
                        job.total,
                        job.succeeded,
                        job.failed,
                        job.completed,
                        job.started_at,
                        job.completed_at,
                        json.dumps(sources_dict, ensure_ascii=False),
                    ),
                )
                conn.commit()

        await job_to_thread(_do_save)

    # ── 公共 API ────────────────────────────────────────────────────────────

    async def create_job(self, total: int, kind: str = "fetch_all") -> JobState:
        """创建新 job 并返回 JobState。

        Args:
            total: 计划采集的数据源总数
            kind: 作业类型（"fetch_all" | "fetch_single"），用于互斥判定

        Returns:
            新创建的 JobState 实例
        """
        async with self._lock:
            job_id = uuid.uuid4().hex[:12]
            now = datetime.now(timezone.utc).isoformat()
            job = JobState(
                job_id=job_id,
                status="running",
                total=total,
                started_at=now,
                kind=kind,
            )
            self._jobs[job_id] = job
            await self._save_job(job)
        return job

    async def get_job(self, job_id: str) -> JobState | None:
        """按 job_id 查询 job 状态。

        Args:
            job_id: job 的唯一标识

        Returns:
            JobState 或 None（未找到）
        """
        async with self._lock:
            return self._jobs.get(job_id)

    async def update_source(self, job_id: str, source_name: str, status: str, message: str = "") -> None:
        """更新单个 source 的采集进度。

        status 为 "completed" / "failed" / "skipped" 时自动累加计数
        （skipped 为独立状态：计入 completed 进度但不计入 succeeded/failed）。

        Args:
            job_id: job 的唯一标识
            source_name: 数据源名称
            status: "running" | "completed" | "failed" | "skipped"
            message: 可选的附加信息（如错误原因）
        """
        async with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            sp = SourceProgress(
                source_name=source_name,
                status=status,
                message=message,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )
            job.sources[source_name] = sp
            if status == "completed":
                job.succeeded += 1
                job.completed += 1
            elif status == "failed":
                job.failed += 1
                job.completed += 1
            elif status == "skipped":
                job.skipped += 1
                job.completed += 1
            # 持久化也在锁内执行，防止 json.dumps 遍历时被其他协程修改
            await self._save_job(job)

    async def mark_completed(self, job_id: str, succeeded: int, failed: int, skipped: int = 0) -> None:
        """标记 job 为已完成。

        Args:
            job_id: job 的唯一标识
            succeeded: 最终成功数（来自 fetch_all 汇总）
            failed: 最终失败数（来自 fetch_all 汇总）
            skipped: 最终跳过数（SKIPPED 独立状态，不污染成功/失败数）
        """
        async with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.status = "completed"
            job.succeeded = succeeded
            job.failed = failed
            job.skipped = skipped
            job.completed = succeeded + failed + skipped
            job.completed_at = datetime.now(timezone.utc).isoformat()
            # 持久化在锁内执行，防止竞态
            await self._save_job(job)

    async def is_any_running(self, kind: str | None = None) -> tuple[bool, str | None]:
        """检查是否有正在运行的 job。

        Args:
            kind: 可选作业类型过滤（如 "fetch_all" / "fetch_single"）。
                  None 表示任意类型。

        Returns:
            (是否运行中, 运行中 job 的 job_id 或 None)
        """
        async with self._lock:
            for jid, job in self._jobs.items():
                if job.status == "running" and (kind is None or job.kind == kind):
                    return True, jid
            return False, None

    async def stop_all(self) -> int:
        """停止所有运行中的 jobs，返回停止的数量。

        将所有 status 为 'running' 或 'pending' 的 job 标记为 'stopped'，
        记录完成时间并持久化到 SQLite。

        Returns:
            实际停止的 job 数量
        """
        stopped = 0
        async with self._lock:
            for _job_id, job in list(self._jobs.items()):
                if job.status in ("running", "pending"):
                    job.status = "stopped"
                    job.completed_at = datetime.now(timezone.utc).isoformat()
                    await self._save_job(job)
                    stopped += 1
        if stopped:
            logger.info("Stopped %d running/pending jobs", stopped)
        return stopped


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 全局单例访问
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_job_manager: JobManager | None = None


def get_job_manager() -> JobManager:
    """获取 JobManager 全局单例。

    首次调用时创建实例，后续调用返回同一实例。

    Returns:
        JobManager 单例
    """
    global _job_manager
    if _job_manager is None:
        _job_manager = JobManager()
    return _job_manager
