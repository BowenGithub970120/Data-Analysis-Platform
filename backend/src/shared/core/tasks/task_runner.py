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

from fastapi import FastAPI

from backend.src.shared.core.tasks.task_queue import task_queue

logger = logging.getLogger(__name__)


async def start_task_workers(app: FastAPI) -> None:
    """启动后台任务 worker（在 lifespan startup 中调用）。"""
    await task_queue.start()
    app.state.task_queue = task_queue
    logger.info("[TaskRunner] 后台任务 worker 已启动")


async def stop_task_workers(app: FastAPI, wait: bool = True) -> None:
    """停止后台任务 worker（在 lifespan shutdown 中调用）。"""
    await task_queue.stop(wait=wait)
    logger.info("[TaskRunner] 后台任务 worker 已停止")
