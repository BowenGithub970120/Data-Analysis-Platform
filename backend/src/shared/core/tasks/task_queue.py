"""
后台任务队列

基于 asyncio.Queue 的进程内任务队列。

特性：
- 异步入队 + Worker 消费模式
- 任务结果存储（内存，可查询）
- 任务取消支持
- 队列深度限制
- Prometheus 指标
"""

import asyncio
import logging
import uuid
from collections.abc import Callable
from contextlib import suppress
from datetime import datetime, timezone
from typing import Any

from prometheus_client import Counter, Gauge

from backend.src.shared.core.tasks.models import Task, TaskResult, TaskStatus

logger = logging.getLogger(__name__)

# ── Prometheus 指标 ──────────────────────────────────────────────────────────────

TASKS_ENQUEUED = Counter(
    "task_queue_enqueued_total",
    "Total tasks enqueued",
    ["func_name"],
)

TASKS_COMPLETED = Counter(
    "task_queue_completed_total",
    "Total tasks completed",
    ["func_name", "status"],
)

TASK_QUEUE_DEPTH = Gauge(
    "task_queue_depth",
    "Current queue depth",
)

TASKS_ACTIVE = Gauge(
    "task_queue_active",
    "Currently running tasks",
)


class TaskQueue:
    """后台任务队列（基于 asyncio.Queue）。

    用法：
        queue = TaskQueue(max_depth=100, num_workers=3)
        await queue.start()

        task_id = await queue.enqueue(my_func, arg1, arg2)
        result = await queue.get_result(task_id)

        await queue.stop()
    """

    def __init__(
        self,
        max_depth: int = 100,
        num_workers: int = 3,
    ) -> None:
        self._queue: asyncio.Queue[Task | None] = asyncio.Queue(maxsize=max_depth)
        self._results: dict[str, TaskResult] = {}
        self._tasks: dict[str, Task] = {}
        self._cancelled: set[str] = set()
        self._num_workers = num_workers
        self._workers: list[asyncio.Task] = []
        self._running = False

    # ── 生命周期 ──────────────────────────────────────────────────────────

    async def start(self) -> None:
        """启动 worker 消费循环（在 lifespan startup 中调用）。"""
        if self._running:
            return
        self._running = True
        for i in range(self._num_workers):
            worker = asyncio.create_task(self._worker_loop(i), name=f"task-worker-{i}")
            self._workers.append(worker)
        logger.info(f"[TaskQueue] 启动 {self._num_workers} 个 worker")

    async def stop(self, wait: bool = True) -> None:
        """停止 worker（在 lifespan shutdown 中调用）。

        Args:
            wait: 是否等待队列中的任务完成
        """
        if not self._running:
            return
        self._running = False

        if wait:
            # 发送 None 哨兵值通知 worker 退出
            for _ in self._workers:
                await self._queue.put(None)

        for worker in self._workers:
            if not worker.done():
                worker.cancel()
                with suppress(asyncio.TimeoutError, asyncio.CancelledError):
                    await asyncio.wait_for(worker, timeout=5.0)

        self._workers.clear()
        logger.info("[TaskQueue] 已停止")

    # ── 任务操作 ──────────────────────────────────────────────────────────

    async def enqueue(
        self,
        func: Callable,
        *args: Any,
        max_retries: int = 0,
        timeout: float = 0,
        **kwargs: Any,
    ) -> str:
        """将任务入队。

        Args:
            func: 要执行的异步函数
            *args: 位置参数
            max_retries: 最大重试次数
            timeout: 超时时间（秒），0 表示无超时
            **kwargs: 关键字参数

        Returns:
            task_id: 任务唯一标识

        Raises:
            asyncio.QueueFull: 队列已满
        """
        task_id = uuid.uuid4().hex[:12]
        task = Task(
            id=task_id,
            func=func,
            args=args,
            kwargs=kwargs,
            max_retries=max_retries,
            timeout=timeout,
        )

        self._tasks[task_id] = task
        await self._queue.put(task)

        func_name = getattr(func, "__qualname__", getattr(func, "__name__", str(func)))
        TASKS_ENQUEUED.labels(func_name=func_name).inc()
        TASK_QUEUE_DEPTH.set(self._queue.qsize())

        logger.debug(f"[TaskQueue] 入队: {task_id} ({func_name})")
        return task_id

    async def cancel(self, task_id: str) -> bool:
        """取消任务（仅对 pending 状态有效）。"""
        task = self._tasks.get(task_id)
        if task and task.status == TaskStatus.PENDING:
            task.status = TaskStatus.CANCELLED
            self._cancelled.add(task_id)
            self._results[task_id] = TaskResult(
                task_id=task_id,
                status=TaskStatus.CANCELLED,
                finished_at=datetime.now(timezone.utc),
            )
            logger.info(f"[TaskQueue] 取消: {task_id}")
            return True
        return False

    async def get_result(self, task_id: str) -> TaskResult | None:
        """获取任务结果。"""
        return self._results.get(task_id)

    def get_stats(self) -> dict[str, Any]:
        """获取队列统计信息。"""
        status_counts: dict[str, int] = {}
        for task in self._tasks.values():
            status_counts[task.status.value] = status_counts.get(task.status.value, 0) + 1

        return {
            "queue_depth": self._queue.qsize(),
            "total_tasks": len(self._tasks),
            "total_results": len(self._results),
            "workers": len(self._workers),
            "running": self._running,
            "status_counts": status_counts,
        }

    # ── Worker 循环 ────────────────────────────────────────────────────────

    async def _worker_loop(self, worker_id: int) -> None:
        """Worker 消费循环。"""
        logger.debug(f"[TaskQueue] Worker-{worker_id} 启动")
        while self._running:
            task = await self._queue.get()
            if task is None:
                # 哨兵值，退出
                self._queue.task_done()
                break

            if task.id in self._cancelled:
                self._cancelled.discard(task.id)
                self._queue.task_done()
                continue

            await self._execute_task(task)
            self._queue.task_done()

        logger.debug(f"[TaskQueue] Worker-{worker_id} 退出")

    async def _execute_task(self, task: Task) -> None:
        """执行任务（含重试和超时控制）。"""
        func_name = getattr(task.func, "__qualname__", getattr(task.func, "__name__", str(task.func)))
        task.status = TaskStatus.RUNNING
        started_at = datetime.now(timezone.utc)

        TASKS_ACTIVE.inc()
        TASK_QUEUE_DEPTH.set(self._queue.qsize())

        max_attempts = task.max_retries + 1
        last_error = ""

        for attempt in range(1, max_attempts + 1):
            try:
                result_value = None

                if task.timeout > 0:
                    result_value = await asyncio.wait_for(
                        task.func(*task.args, **task.kwargs),
                        timeout=task.timeout,
                    )
                else:
                    result_value = await task.func(*task.args, **task.kwargs)

                # 成功
                task.status = TaskStatus.SUCCESS
                self._results[task.id] = TaskResult(
                    task_id=task.id,
                    status=TaskStatus.SUCCESS,
                    result=result_value,
                    started_at=started_at,
                    finished_at=datetime.now(timezone.utc),
                    attempts=attempt,
                )
                TASKS_COMPLETED.labels(func_name=func_name, status="success").inc()
                logger.info(f"[TaskQueue] 完成: {task.id} ({func_name}) attempt={attempt}")
                break

            except asyncio.TimeoutError:
                last_error = f"超时 ({task.timeout}s)"
                task.status = TaskStatus.TIMEOUT
                logger.warning(f"[TaskQueue] 超时: {task.id} ({func_name}) attempt={attempt}")
                break  # 超时不重试

            except asyncio.CancelledError:
                task.status = TaskStatus.CANCELLED
                logger.info(f"[TaskQueue] 被取消: {task.id}")
                break

            except Exception as e:
                last_error = str(e)
                logger.warning(f"[TaskQueue] 失败: {task.id} ({func_name}) attempt={attempt}/{max_attempts}: {e}")

        else:
            # 所有重试都失败
            task.status = TaskStatus.FAILED
            self._results[task.id] = TaskResult(
                task_id=task.id,
                status=TaskStatus.FAILED,
                error=last_error,
                started_at=started_at,
                finished_at=datetime.now(timezone.utc),
                attempts=max_attempts,
            )
            TASKS_COMPLETED.labels(func_name=func_name, status="failed").inc()
            logger.error(f"[TaskQueue] 最终失败: {task.id} ({func_name}): {last_error}")

        # 记录失败/超时结果（成功在上面已记录）
        if task.status in (TaskStatus.FAILED, TaskStatus.TIMEOUT, TaskStatus.CANCELLED):
            if task.id not in self._results:
                self._results[task.id] = TaskResult(
                    task_id=task.id,
                    status=task.status,
                    error=last_error,
                    started_at=started_at,
                    finished_at=datetime.now(timezone.utc),
                    attempts=max_attempts,
                )
            TASKS_COMPLETED.labels(func_name=func_name, status=task.status.value).inc()

            # 发布任务失败事件
            try:
                from backend.src.shared.core.events import event_bus
                from backend.src.shared.core.events.models import DomainEvent, EventType

                await event_bus.apublish(
                    DomainEvent(
                        type=EventType.TASK_FAILED,
                        aggregate_id=task.id,
                        payload={"func": func_name, "error": last_error, "status": task.status.value},
                    )
                )
            except Exception as _exc:
                logger.exception("Suppressed error in task_queue")
                pass

        TASKS_ACTIVE.dec()

        # 成功时也发布事件
        if task.status == TaskStatus.SUCCESS:
            try:
                from backend.src.shared.core.events import event_bus
                from backend.src.shared.core.events.models import DomainEvent, EventType

                await event_bus.apublish(
                    DomainEvent(
                        type=EventType.TASK_COMPLETED,
                        aggregate_id=task.id,
                        payload={"func": func_name},
                    )
                )
            except Exception as _exc:
                logger.exception("Suppressed error in task_queue")
                pass


# ── 全局任务队列单例 ──────────────────────────────────────────────────────────
task_queue = TaskQueue()
