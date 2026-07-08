"""
Celery-like Task Queue Adapter
================================
轻量级异步任务队列抽象层，支持：
1. 进程内任务（InProcessTaskQueue）：MVP，默认
2. Redis + RQ（RedisTaskQueue）：P1 阶段
3. Celery（CeleryTaskQueue）：P2 阶段

对标：Celery / RQ / Dramatiq
MVP 范围：进程内队列 + 优先级 + 重试
"""
from __future__ import annotations

import asyncio
import logging
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable
from uuid import uuid4

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    PENDING = 'pending'
    RUNNING = 'running'
    SUCCESS = 'success'
    FAILED = 'failed'
    RETRYING = 'retrying'


@dataclass
class Task:
    """任务定义"""
    id: str
    name: str
    args: tuple = ()
    kwargs: dict = field(default_factory=dict)
    priority: int = 5  # 1-10，越小越优先
    max_retries: int = 3
    retry_count: int = 0
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: str | None = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: datetime | None = None
    finished_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'priority': self.priority,
            'status': self.status.value,
            'retry_count': self.retry_count,
            'error': self.error,
            'created_at': self.created_at.isoformat(),
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'finished_at': self.finished_at.isoformat() if self.finished_at else None
        }


class InProcessTaskQueue:
    """
    进程内任务队列（MVP）
    - 适合单机 + 低并发场景
    - 任务按优先级排序
    - 自动重试
    """

    def __init__(self, max_concurrent: int = 4) -> None:
        self._tasks: dict[str, Task] = {}
        self._queue: list[str] = []  # task IDs ordered by priority
        self._handlers: dict[str, Callable] = {}
        self._max_concurrent = max_concurrent
        self._running = 0
        self._lock = asyncio.Lock()
        self._worker_task: asyncio.Task | None = None

    def register(self, name: str, handler: Callable) -> None:
        """注册任务处理器"""
        self._handlers[name] = handler
        logger.info('注册任务处理器：%s', name)

    async def enqueue(
        self,
        name: str,
        *args: Any,
        priority: int = 5,
        max_retries: int = 3,
        **kwargs: Any
    ) -> str:
        """入队任务"""
        if name not in self._handlers:
            raise ValueError(f'任务 {name} 未注册')

        task_id = str(uuid4())
        task = Task(
            id=task_id,
            name=name,
            args=args,
            kwargs=kwargs,
            priority=priority,
            max_retries=max_retries
        )
        async with self._lock:
            self._tasks[task_id] = task
            # 插入到队列（按优先级排序）
            inserted = False
            for i, existing_id in enumerate(self._queue):
                if self._tasks[existing_id].priority > priority:
                    self._queue.insert(i, task_id)
                    inserted = True
                    break
            if not inserted:
                self._queue.append(task_id)

        logger.info('入队任务：%s (id=%s, priority=%d)', name, task_id, priority)
        return task_id

    async def start_worker(self) -> None:
        """启动 worker 循环"""
        if self._worker_task is not None:
            return

        async def worker_loop() -> None:
            while True:
                if self._running >= self._max_concurrent or not self._queue:
                    await asyncio.sleep(0.1)
                    continue

                async with self._lock:
                    if not self._queue:
                        await asyncio.sleep(0.1)
                        continue
                    task_id = self._queue.pop(0)
                    self._running += 1

                asyncio.create_task(self._execute(task_id))

        self._worker_task = asyncio.create_task(worker_loop())
        logger.info('TaskQueue worker 已启动（max_concurrent=%d）', self._max_concurrent)

    async def stop_worker(self) -> None:
        if self._worker_task is not None:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
            self._worker_task = None
            logger.info('TaskQueue worker 已停止')

    async def _execute(self, task_id: str) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            self._running -= 1
            return

        handler = self._handlers.get(task.name)
        if handler is None:
            task.status = TaskStatus.FAILED
            task.error = f'Handler not found: {task.name}'
            task.finished_at = datetime.now()
            self._running -= 1
            return

        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()

        try:
            if asyncio.iscoroutinefunction(handler):
                result = await handler(*task.args, **task.kwargs)
            else:
                result = handler(*task.args, **task.kwargs)

            task.result = result
            task.status = TaskStatus.SUCCESS
            task.finished_at = datetime.now()
            logger.info('任务成功：%s (id=%s)', task.name, task.id)
        except Exception as e:
            task.error = f'{type(e).__name__}: {e}\n{traceback.format_exc()}'
            task.retry_count += 1

            if task.retry_count < task.max_retries:
                task.status = TaskStatus.RETRYING
                async with self._lock:
                    self._queue.append(task.id)
                logger.warning('任务失败，将重试：%s (id=%s, retry=%d/%d)',
                               task.name, task.id, task.retry_count, task.max_retries)
            else:
                task.status = TaskStatus.FAILED
                task.finished_at = datetime.now()
                logger.error('任务失败，已达最大重试次数：%s (id=%s)', task.name, task.id)
        finally:
            self._running -= 1

    def get_task(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)

    def list_tasks(self, status: TaskStatus | None = None) -> list[Task]:
        tasks = list(self._tasks.values())
        if status is not None:
            tasks = [t for t in tasks if t.status == status]
        return tasks

    def stats(self) -> dict[str, Any]:
        """队列统计"""
        status_counts: dict[str, int] = {}
        for t in self._tasks.values():
            status_counts[t.status.value] = status_counts.get(t.status.value, 0) + 1
        return {
            'total': len(self._tasks),
            'queue_size': len(self._queue),
            'running': self._running,
            'max_concurrent': self._max_concurrent,
            'by_status': status_counts
        }


# 全局单例
_queue: InProcessTaskQueue | None = None


def get_task_queue() -> InProcessTaskQueue:
    global _queue
    if _queue is None:
        _queue = InProcessTaskQueue()
    return _queue
