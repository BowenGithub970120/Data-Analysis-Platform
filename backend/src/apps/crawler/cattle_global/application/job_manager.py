"""Job 状态管理器 —— fire-and-forget 模式的内存任务状态跟踪。

为"一键采集全部"端点提供异步任务的生命周期管理：
- 创建 job → 实时更新各 source 进度 → 标记完成
- 线程安全：asyncio.Lock 保护所有字典操作
- 单例：get_job_manager() 提供全局唯一实例
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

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
    completed: int = 0
    started_at: str = ""
    completed_at: str = ""
    sources: dict[str, SourceProgress] = field(default_factory=dict)
    background_task: asyncio.Task | None = None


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

    async def create_job(self, total: int) -> JobState:
        """创建新 job 并返回 JobState。

        调用方负责：
        - 将 asyncio.Task 赋值给 job.background_task
        - 在任务中调用 update_source / mark_completed 更新进度

        Args:
            total: 计划采集的数据源总数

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
            )
            self._jobs[job_id] = job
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

    async def update_source(
        self, job_id: str, source_name: str, status: str, message: str = ""
    ) -> None:
        """更新单个 source 的采集进度。

        status 为 "completed" 或 "failed" 时自动累加计数。

        Args:
            job_id: job 的唯一标识
            source_name: 数据源名称
            status: "running" | "completed" | "failed"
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

    async def mark_completed(
        self, job_id: str, succeeded: int, failed: int
    ) -> None:
        """标记 job 为已完成。

        Args:
            job_id: job 的唯一标识
            succeeded: 最终成功数（来自 fetch_all 汇总）
            failed: 最终失败数（来自 fetch_all 汇总）
        """
        async with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.status = "completed"
            job.succeeded = succeeded
            job.failed = failed
            job.completed = succeeded + failed
            job.completed_at = datetime.now(timezone.utc).isoformat()

    async def is_any_running(self) -> tuple[bool, str | None]:
        """检查是否有正在运行的 job。

        Returns:
            (是否运行中, 运行中 job 的 job_id 或 None)
        """
        async with self._lock:
            for jid, job in self._jobs.items():
                if job.status == "running":
                    return True, jid
            return False, None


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
