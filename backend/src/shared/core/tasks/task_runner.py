"""
后台任务 Worker 管理器

在 FastAPI lifespan 中管理 TaskQueue 的启动和关闭。

用法（在 lifespan.py 中）：
    from backend.src.shared.core.tasks.task_runner import start_task_workers, stop_task_workers

    # startup
    await start_task_workers(app)

    # shutdown
    await stop_task_workers(app)
"""

import logging
import warnings

from fastapi import FastAPI

from backend.src.shared.core.tasks.task_queue import task_queue

logger = logging.getLogger(__name__)


async def start_task_workers(app: FastAPI) -> None:
    """启动后台任务 worker（在 lifespan startup 中调用）。

    ⚠️ DEPRECATED：shared.core.tasks 已进入退役流程，请迁移到 shared.core.jobs。
    真实迁移需随 JOB_BACKEND=db + migrations 灰度，不在本次批量改动范围。
    """
    warnings.warn(
        "start_task_workers (shared.core.tasks) 已弃用，请迁移到 shared.core.jobs 的 job 消费循环。",
        DeprecationWarning,
        stacklevel=2,
    )
    await task_queue.start()
    app.state.task_queue = task_queue
    logger.info("[TaskRunner] 后台任务 worker 已启动（已弃用路径，待迁移 jobs）")


async def stop_task_workers(app: FastAPI, wait: bool = True) -> None:
    """停止后台任务 worker（在 lifespan shutdown 中调用）。⚠️ DEPRECATED，见 start_task_workers。"""
    warnings.warn(
        "stop_task_workers (shared.core.tasks) 已弃用，请迁移到 shared.core.jobs 的 job 消费循环。",
        DeprecationWarning,
        stacklevel=2,
    )
    await task_queue.stop(wait=wait)
    logger.info("[TaskRunner] 后台任务 worker 已停止（已弃用路径，待迁移 jobs）")
