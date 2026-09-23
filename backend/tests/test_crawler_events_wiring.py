"""ADR-025 后端事件总线接线验证（纯内存，无 DB / 网络）。

锁定 crawler→normalize→analytics 试点的最小可用链路：
- 订阅注册（CRAWL_COMPLETED 有 handler）
- 启动期自检（无 handler 时抛错）
- 发布不抛异常、handler 被调用
- 新事件类型 NORMALIZED / READ_MODEL_STALE 已定义
"""

from __future__ import annotations

import logging

import pytest

from backend.src.apps.crawler.events import (
    assert_required_subscriptions,
    register_crawler_event_subscriptions,
)
from backend.src.shared.core.events import DomainEvent, EventType, event_bus


@pytest.fixture(autouse=True)
def _isolate_bus():
    event_bus.clear()
    yield
    event_bus.clear()


def test_required_event_has_subscriber_after_register():
    assert event_bus.get_handler_count(EventType.CRAWL_COMPLETED) == 0
    register_crawler_event_subscriptions()
    assert event_bus.get_handler_count(EventType.CRAWL_COMPLETED) >= 1


def test_self_check_passes_when_registered():
    register_crawler_event_subscriptions()
    assert_required_subscriptions()  # must not raise


def test_self_check_raises_when_no_handler():
    # 未注册任何 handler 时，启动期自检必须中止启动
    with pytest.raises(RuntimeError):
        assert_required_subscriptions()


def test_publish_dispatches_to_handler(caplog):
    caplog.set_level(logging.INFO, logger="backend.src.apps.crawler.events")
    register_crawler_event_subscriptions()
    event = DomainEvent(
        type=EventType.CRAWL_COMPLETED,
        aggregate_id="mexico",
        payload={"rows_inserted": 14, "rows_updated": 0, "rows_errors": 0, "success": True},
    )
    event_bus.publish(event)  # 同步分发，不应抛异常
    assert any("CRAWL_COMPLETED" in r.message for r in caplog.records)


def test_normalized_subscriber_registered_and_dispatches(caplog):
    caplog.set_level(logging.INFO, logger="backend.src.apps.crawler.events")
    register_crawler_event_subscriptions()
    assert event_bus.get_handler_count(EventType.NORMALIZED) >= 1
    event = DomainEvent(
        type=EventType.NORMALIZED,
        aggregate_id="argentina",
        payload={"rows_inserted": 100, "rows_updated": 0, "rows_errors": 0, "success": True},
    )
    event_bus.publish(event)
    assert any("NORMALIZED" in r.message for r in caplog.records)


def test_new_event_types_defined():
    assert EventType.NORMALIZED == "market.normalized"
    assert EventType.READ_MODEL_STALE == "analytics.read_model_stale"
