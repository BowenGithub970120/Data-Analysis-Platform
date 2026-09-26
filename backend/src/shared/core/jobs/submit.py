"""submit_job 门面（J02/J03）：按 JOB_BACKEND 把任务派到进程内或 worker_jobs 表。

- ``memory``（默认/现状）→ handler 注册表 + ``asyncio.create_task`` **进程内即发即弃**
  （无持久化、无重试、进程重启即丢 —— 这正是 db 模式存在的理由）；
- ``db`` → 写 ``worker_jobs`` 表（幂等键 + 原子认领），由消费循环取走，跨进程恰好一次。

两种后端走**同一个 handler 注册表**（consumer.register_handler）—— 对拍一致性是结构性的。
现有调用方（backtest advanced_router 等）本批不改，J05 切换时统一改写。
"""

from __future__ import annotations

import asyncio
import logging
import uuid

logger = logging.getLogger(__name__)


async def submit_job(
    job_type: str,
    payload: dict | None = None,
    *,
    idempotency_key: str | None = None,
    priority: int = 5,
) -> str:
    """提交任务。memory → ``mem:<id>``；db → ``db:<job_id>``（前缀让排障不混后端）。"""
    from backend.src.shared.core.jobs.backend import DB, MEMORY, get_backend
    from backend.src.shared.core.jobs.consumer import run_handler_async

    backend = get_backend()
    if backend == MEMORY:
        asyncio.create_task(run_handler_async(job_type, payload or {}))
        return f"mem:{uuid.uuid4().hex[:12]}"
    if backend == DB:
        from backend.src.shared.core.jobs import store

        job_id, created = store.enqueue(job_type, payload, idempotency_key=idempotency_key, priority=priority)
        if not created:
            logger.info("[JobSubmit] 幂等命中：job_type=%s 返回既有 job_id=%s", job_type, job_id)
        return f"db:{job_id}"
    raise RuntimeError(f"未知 JOB_BACKEND={backend!r}")  # pragma: no cover - resolve 已兜底
