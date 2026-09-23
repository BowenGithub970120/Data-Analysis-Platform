"""
Phase 1 基础设施单元测试

覆盖：
- 1.4 请求追踪中间件 (RequestIdMiddleware)
- 1.3 统一错误处理 (BizError / ErrorCode / handlers)
- 1.1 领域事件总线 (EventBus)
- 1.2 后台任务队列 (TaskQueue)
"""

import asyncio
from datetime import datetime

import pytest
from fastapi import FastAPI, Request
from starlette.testclient import TestClient

# ── 1.4 请求追踪中间件测试 ──────────────────────────────────────────────────


class TestRequestIdMiddleware:
    """请求追踪中间件测试"""

    def test_middleware_generates_request_id(self):
        """自动生成 X-Request-ID"""
        from backend.src.shared.core.middleware.request_id import RequestIdMiddleware

        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)

        @app.get("/test")
        def test_route(request: Request):
            return {"request_id": request.state.request_id}

        client = TestClient(app)
        resp = client.get("/test")
        assert resp.status_code == 200
        data = resp.json()
        assert "request_id" in data
        assert len(data["request_id"]) == 8
        assert "X-Request-ID" in resp.headers

    def test_middleware_propagates_incoming_request_id(self):
        """透传客户端传入的 X-Request-ID"""
        from backend.src.shared.core.middleware.request_id import RequestIdMiddleware

        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)

        @app.get("/test")
        def test_route(request: Request):
            return {"request_id": request.state.request_id}

        client = TestClient(app)
        resp = client.get("/test", headers={"X-Request-ID": "custom-123"})
        data = resp.json()
        assert data["request_id"] == "custom-123"
        assert resp.headers["X-Request-ID"] == "custom-123"

    def test_get_request_id_contextvar(self):
        """ContextVar 正确设置和重置"""
        from backend.src.shared.core.middleware.request_id import _request_id_ctx, get_request_id

        # 默认为空
        assert get_request_id() == ""

        token = _request_id_ctx.set("test-abc")
        assert get_request_id() == "test-abc"
        _request_id_ctx.reset(token)
        assert get_request_id() == ""


# ── 1.3 统一错误处理测试 ──────────────────────────────────────────────────


class TestErrorCode:
    """错误码测试"""

    def test_error_code_values(self):
        """错误码分组正确"""
        from backend.src.shared.core.errors.codes import ErrorCode

        assert ErrorCode.INTERNAL_ERROR.startswith("1")
        assert ErrorCode.BACKTEST_RUNNING.startswith("2")
        assert ErrorCode.DATA_SOURCE_UNAVAILABLE.startswith("3")
        assert ErrorCode.CACHE_UNAVAILABLE.startswith("4")
        assert ErrorCode.ALERT_NOT_FOUND.startswith("5")

    def test_get_error_message(self):
        """错误码消息映射正确"""
        from backend.src.shared.core.errors.codes import ErrorCode, get_error_message

        assert get_error_message(ErrorCode.NOT_FOUND) == "资源不存在"
        assert get_error_message(ErrorCode.BACKTEST_RUNNING) == "回测正在执行中"

    def test_unknown_error_code_message(self):
        """未知错误码返回默认消息"""
        from backend.src.shared.core.errors.codes import get_error_message

        msg = get_error_message("9999")
        assert msg == "未知错误"


class TestBizError:
    """业务异常测试"""

    def test_biz_error_default_status_code(self):
        """默认状态码根据错误码前缀推断"""
        from backend.src.shared.core.errors.codes import ErrorCode
        from backend.src.shared.core.errors.exceptions import BizError

        # 通用域 → 500
        err = BizError(ErrorCode.INTERNAL_ERROR)
        assert err.status_code == 500

        # 量化域 → 400
        err = BizError(ErrorCode.BACKTEST_RUNNING)
        assert err.status_code == 400

        # 市场域 → 502
        err = BizError(ErrorCode.DATA_SOURCE_UNAVAILABLE)
        assert err.status_code == 502

    def test_biz_error_custom_message(self):
        """自定义消息"""
        from backend.src.shared.core.errors.exceptions import BizError

        err = BizError("1003", message="策略不存在")
        assert err.message == "策略不存在"

    def test_biz_error_to_response(self):
        """转换为 ErrorResponse"""
        from backend.src.shared.core.errors.exceptions import BizError

        err = BizError("1003", message="找不到", detail={"field": "id"})
        resp = err.to_response(request_id="req-123")

        assert resp.code == "1003"
        assert resp.message == "找不到"
        assert resp.detail == {"field": "id"}
        assert resp.request_id == "req-123"
        assert isinstance(resp.timestamp, datetime)

    def test_not_found_error(self):
        """NotFoundError"""
        from backend.src.shared.core.errors.exceptions import NotFoundError

        err = NotFoundError("策略不存在")
        assert err.status_code == 404
        assert err.code == "1003"

    def test_permission_error(self):
        """PermissionError"""
        from backend.src.shared.core.errors.exceptions import PermissionError

        err = PermissionError()
        assert err.status_code == 403

    def test_validation_error(self):
        """ValidationError"""
        from backend.src.shared.core.errors.exceptions import ValidationError

        err = ValidationError()
        assert err.status_code == 422


class TestErrorHandlers:
    """全局异常处理器测试"""

    def _create_app(self) -> FastAPI:
        app = FastAPI()
        from backend.src.shared.core.errors.handlers import register_error_handlers

        register_error_handlers(app)
        return app

    def test_biz_error_handler(self):
        """BizError 返回结构化响应"""
        app = self._create_app()
        from backend.src.shared.core.errors.exceptions import BizError

        @app.get("/test-biz")
        def test_biz():
            raise BizError("1003", message="资源不存在")

        client = TestClient(app)
        resp = client.get("/test-biz")
        assert resp.status_code == 404
        data = resp.json()
        assert data["code"] == "1003"
        assert data["message"] == "资源不存在"

    def test_validation_error_handler(self):
        """RequestValidationError 返回 422"""
        app = self._create_app()
        from fastapi import Query

        @app.get("/test-val")
        def test_val(limit: int = Query(gt=0, le=100)):
            return {"ok": True}

        client = TestClient(app)
        resp = client.get("/test-val?limit=-1")
        assert resp.status_code == 422
        data = resp.json()
        assert "code" in data
        assert data["code"] == "1002"


# ── 1.1 领域事件总线测试 ──────────────────────────────────────────────────


class TestDomainEvent:
    """领域事件模型测试"""

    def test_domain_event_creation(self):
        """创建领域事件"""
        from backend.src.shared.core.events.models import DomainEvent, EventType

        event = DomainEvent(
            type=EventType.BACKTEST_COMPLETED,
            aggregate_id="bt-001",
            payload={"return": 0.15},
        )

        assert event.type == EventType.BACKTEST_COMPLETED
        assert event.aggregate_id == "bt-001"
        assert event.payload == {"return": 0.15}
        assert isinstance(event.timestamp, datetime)

    def test_domain_event_type_domain(self):
        """事件域提取"""
        from backend.src.shared.core.events.models import DomainEvent, EventType

        event = DomainEvent(type=EventType.BACKTEST_COMPLETED, aggregate_id="bt-001")
        assert event.type_domain == "quant"

        event2 = DomainEvent(type=EventType.ALERT_TRIGGERED, aggregate_id="a-001")
        assert event2.type_domain == "monitor"

    def test_domain_event_str(self):
        """事件字符串表示"""
        from backend.src.shared.core.events.models import DomainEvent, EventType

        event = DomainEvent(type=EventType.CRAWL_COMPLETED, aggregate_id="c-001")
        assert "market.crawl_completed" in str(event)


class TestEventBus:
    """事件总线测试"""

    def setup_method(self):
        """每个测试用例使用独立的事件总线"""
        from backend.src.shared.core.events.event_bus import EventBus

        self.bus = EventBus()

    def test_subscribe_and_publish_sync(self):
        """同步订阅和发布"""
        from backend.src.shared.core.events.models import DomainEvent, EventType

        received = []

        def handler(event: DomainEvent):
            received.append(event)

        self.bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        event = DomainEvent(type=EventType.BACKTEST_COMPLETED, aggregate_id="bt-001")
        self.bus.publish(event)

        assert len(received) == 1
        assert received[0].aggregate_id == "bt-001"

    @pytest.mark.asyncio
    async def test_subscribe_and_publish_async(self):
        """异步订阅和发布"""
        from backend.src.shared.core.events.models import DomainEvent, EventType

        received = []

        async def handler(event: DomainEvent):
            received.append(event)

        self.bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        event = DomainEvent(type=EventType.BACKTEST_COMPLETED, aggregate_id="bt-001")
        await self.bus.apublish(event)

        assert len(received) == 1

    def test_handler_error_does_not_block_others(self):
        """单个 handler 错误不阻断其他 handler"""
        from backend.src.shared.core.events.models import DomainEvent, EventType

        results = []

        def handler_ok(event: DomainEvent):
            results.append("ok")

        def handler_fail(event: DomainEvent):
            raise RuntimeError("boom")

        def handler_ok2(event: DomainEvent):
            results.append("ok2")

        self.bus.subscribe(EventType.CRAWL_COMPLETED, handler_ok)
        self.bus.subscribe(EventType.CRAWL_COMPLETED, handler_fail)
        self.bus.subscribe(EventType.CRAWL_COMPLETED, handler_ok2)

        event = DomainEvent(type=EventType.CRAWL_COMPLETED, aggregate_id="c-001")
        self.bus.publish(event)

        assert "ok" in results
        assert "ok2" in results

    def test_unsubscribe(self):
        """取消订阅"""
        from backend.src.shared.core.events.models import DomainEvent, EventType

        count = [0]

        def handler(event: DomainEvent):
            count[0] += 1

        self.bus.subscribe(EventType.ALERT_TRIGGERED, handler)
        self.bus.unsubscribe(EventType.ALERT_TRIGGERED, handler)

        event = DomainEvent(type=EventType.ALERT_TRIGGERED, aggregate_id="a-001")
        self.bus.publish(event)
        assert count[0] == 0

    def test_get_stats(self):
        """统计信息"""
        from backend.src.shared.core.events.models import EventType

        self.bus.subscribe(EventType.BACKTEST_COMPLETED, lambda e: None)
        self.bus.subscribe(EventType.ALERT_TRIGGERED, lambda e: None)
        self.bus.subscribe(EventType.ALERT_TRIGGERED, lambda e: None)

        stats = self.bus.get_stats()
        assert stats["registered_types"] == 2
        assert stats["handlers_by_type"][EventType.BACKTEST_COMPLETED.value] == 1
        assert stats["handlers_by_type"][EventType.ALERT_TRIGGERED.value] == 2


# ── 1.2 后台任务队列测试 ──────────────────────────────────────────────────


class TestTaskQueue:
    """任务队列测试"""

    @pytest.mark.asyncio
    async def test_enqueue_and_get_result(self):
        """任务入队和结果查询"""
        from backend.src.shared.core.tasks.task_queue import TaskQueue

        queue = TaskQueue(num_workers=1)

        async def simple_task(x: int) -> int:
            return x * 2

        await queue.start()
        task_id = await queue.enqueue(simple_task, 21)

        # 等待任务完成
        for _ in range(10):
            result = await queue.get_result(task_id)
            if result and result.status.value == "success":
                break
            await asyncio.sleep(0.05)

        await queue.stop(wait=True)

        result = await queue.get_result(task_id)
        assert result is not None
        assert result.status.value == "success"
        assert result.result == 42

    @pytest.mark.asyncio
    async def test_task_failure(self):
        """任务失败不重试"""
        from backend.src.shared.core.tasks.task_queue import TaskQueue

        queue = TaskQueue(num_workers=1)

        async def failing_task():
            raise ValueError("test error")

        await queue.start()
        task_id = await queue.enqueue(failing_task)

        for _ in range(10):
            result = await queue.get_result(task_id)
            if result and result.status.value == "failed":
                break
            await asyncio.sleep(0.05)

        await queue.stop(wait=True)

        result = await queue.get_result(task_id)
        assert result is not None
        assert result.status.value == "failed"
        assert "test error" in result.error

    @pytest.mark.asyncio
    async def test_task_retry(self):
        """任务重试"""
        from backend.src.shared.core.tasks.task_queue import TaskQueue

        queue = TaskQueue(num_workers=1)
        attempt_count = [0]

        async def flaky_task():
            attempt_count[0] += 1
            if attempt_count[0] < 2:
                raise ValueError("not yet")
            return "ok"

        await queue.start()
        task_id = await queue.enqueue(flaky_task, max_retries=2)

        for _ in range(20):
            result = await queue.get_result(task_id)
            if result and result.status.value == "success":
                break
            await asyncio.sleep(0.05)

        await queue.stop(wait=True)

        result = await queue.get_result(task_id)
        assert result is not None
        assert result.status.value == "success"
        assert result.attempts == 2

    @pytest.mark.asyncio
    async def test_task_cancel(self):
        """任务取消"""
        from backend.src.shared.core.tasks.task_queue import TaskQueue

        queue = TaskQueue(num_workers=0)  # 0 workers = 不会消费

        async def slow_task():
            await asyncio.sleep(10)

        task_id = await queue.enqueue(slow_task)
        cancelled = await queue.cancel(task_id)
        assert cancelled is True

        result = await queue.get_result(task_id)
        assert result is not None
        assert result.status.value == "cancelled"

        await queue.stop(wait=False)

    @pytest.mark.asyncio
    async def test_task_timeout(self):
        """任务超时"""
        from backend.src.shared.core.tasks.task_queue import TaskQueue

        queue = TaskQueue(num_workers=1)

        async def slow_task():
            await asyncio.sleep(10)

        await queue.start()
        task_id = await queue.enqueue(slow_task, timeout=0.1)

        for _ in range(20):
            result = await queue.get_result(task_id)
            if result and result.status.value in ("timeout", "success"):
                break
            await asyncio.sleep(0.05)

        await queue.stop(wait=True)

        result = await queue.get_result(task_id)
        assert result is not None
        assert result.status.value == "timeout"

    def test_get_stats(self):
        """队列统计信息"""
        from backend.src.shared.core.tasks.task_queue import TaskQueue

        queue = TaskQueue(num_workers=2)
        stats = queue.get_stats()
        # workers 未 start 时为 0（活跃 worker 数）
        assert stats["workers"] == 0
        assert stats["running"] is False
