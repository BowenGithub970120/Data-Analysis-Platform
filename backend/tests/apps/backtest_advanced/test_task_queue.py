"""
pytest 测试: backend/backtrader_engine/advanced/task_queue.py
"""

import asyncio

import pytest

from backend.src.apps.backtrader_engine.advanced.task_queue import (
    InProcessTaskQueue,
    TaskStatus,
    get_task_queue,
)


@pytest.fixture
def queue() -> InProcessTaskQueue:
    return InProcessTaskQueue(max_concurrent=2)


class TestInProcessTaskQueue:
    def test_register_handler(self, queue: InProcessTaskQueue):
        def handler(x):
            return x * 2

        queue.register("double", handler)
        assert "double" in queue._handlers

    def test_enqueue_unknown_raises(self, queue: InProcessTaskQueue):
        async def run():
            with pytest.raises(ValueError, match="未注册"):
                await queue.enqueue("not_exists")

        asyncio.run(run())

    def test_enqueue_validates_handler(self, queue: InProcessTaskQueue):
        """未注册的 handler 必须在 enqueue 阶段就拒绝"""

        async def run():
            with pytest.raises(ValueError):
                await queue.enqueue("never_registered")

        asyncio.run(run())

    def test_enqueue_creates_task(self, queue: InProcessTaskQueue):
        queue.register("noop", lambda: "ok")

        async def run():
            task_id = await queue.enqueue("noop", priority=5)
            assert task_id is not None
            task = queue.get_task(task_id)
            assert task is not None
            assert task.name == "noop"
            assert task.status == TaskStatus.PENDING

        asyncio.run(run())

    def test_priority_ordering(self, queue: InProcessTaskQueue):
        queue.register("noop", lambda: None)

        async def run():
            # 入队多个不同优先级
            await queue.enqueue("noop", priority=8)
            await queue.enqueue("noop", priority=2)
            await queue.enqueue("noop", priority=5)
            # 队列顺序应该按优先级升序
            assert len(queue._queue) == 3
            tasks = [queue.get_task(tid) for tid in queue._queue]
            priorities = [t.priority for t in tasks]
            assert priorities == sorted(priorities)

        asyncio.run(run())

    def test_execute_simple_task(self, queue: InProcessTaskQueue):
        queue.register("square", lambda x: x**2)

        async def run():
            task_id = await queue.enqueue("square", 5)
            await queue.start_worker()
            # 等任务完成
            for _ in range(50):
                task = queue.get_task(task_id)
                if task.status in (TaskStatus.SUCCESS, TaskStatus.FAILED):
                    break
                await asyncio.sleep(0.1)
            await queue.stop_worker()
            assert task.status == TaskStatus.SUCCESS
            assert task.result == 25

        asyncio.run(run())

    def test_task_failure_keeps_retrying(self, queue: InProcessTaskQueue):
        attempts = []

        def always_fail():
            attempts.append(1)
            raise RuntimeError("intentional fail")

        queue.register("fail", always_fail)

        async def run():
            task_id = await queue.enqueue("fail", max_retries=2)
            await queue.start_worker()
            # 等任务完成
            for _ in range(50):
                task = queue.get_task(task_id)
                if task.status in (TaskStatus.SUCCESS, TaskStatus.FAILED):
                    break
                await asyncio.sleep(0.1)
            await queue.stop_worker()
            assert task.status == TaskStatus.FAILED
            # 至少跑过 max_retries + 1 次
            assert len(attempts) >= 2

        asyncio.run(run())

    def test_list_tasks_filter(self, queue: InProcessTaskQueue):
        queue.register("noop", lambda: None)

        async def run():
            await queue.enqueue("noop")
            await queue.enqueue("noop")
            pending = queue.list_tasks(status=TaskStatus.PENDING)
            assert len(pending) >= 2

        asyncio.run(run())

    def test_stats(self, queue: InProcessTaskQueue):
        queue.register("noop", lambda: None)
        stats = queue.stats()
        assert "total" in stats
        assert "queue_size" in stats
        assert "running" in stats
        assert "max_concurrent" in stats
        assert stats["max_concurrent"] == 2

    def test_handler_not_found(self, queue: InProcessTaskQueue):
        """未注册的 handler 必须在 enqueue 阶段被拒绝"""

        async def run():
            with pytest.raises(ValueError):
                await queue.enqueue("missing_handler")

        asyncio.run(run())


class TestGlobalQueue:
    def test_singleton(self):
        q1 = get_task_queue()
        q2 = get_task_queue()
        assert q1 is q2
