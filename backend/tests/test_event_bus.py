"""
测试 backend.src.shared.core.events.event_bus — 进程内事件总线
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from backend.src.shared.core.events.event_bus import EventBus
from backend.src.shared.core.events.models import DomainEvent, EventType


@pytest.fixture
def event_bus():
    bus = EventBus()
    yield bus
    bus.clear()


@pytest.fixture
def domain_event():
    return DomainEvent(
        type=EventType.BACKTEST_COMPLETED,
        aggregate_id="bt-001",
        payload={"return": 0.15},
    )


class TestEventBusInit:
    def test_initial_state_empty(self, event_bus):
        assert event_bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 0
        assert event_bus.get_stats()["registered_types"] == 0

    def test_get_stats_returns_dict(self, event_bus):
        stats = event_bus.get_stats()
        assert "registered_types" in stats
        assert "handlers_by_type" in stats


class TestEventBusSubscribe:
    def test_subscribe_sync_handler(self, event_bus):
        def handler(event: DomainEvent):
            pass

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        assert event_bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 1

    def test_subscribe_async_handler(self, event_bus):
        async def handler(event: DomainEvent):
            pass

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        assert event_bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 1

    def test_subscribe_multiple_handlers(self, event_bus):
        def handler1(event: DomainEvent):
            pass

        def handler2(event: DomainEvent):
            pass

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, handler1)
        event_bus.subscribe(EventType.BACKTEST_COMPLETED, handler2)
        assert event_bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 2

    def test_subscribe_different_event_types(self, event_bus):
        def handler(event: DomainEvent):
            pass

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        event_bus.subscribe(EventType.STRATEGY_CREATED, handler)
        assert event_bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 1
        assert event_bus.get_handler_count(EventType.STRATEGY_CREATED) == 1


class TestEventBusUnsubscribe:
    def test_unsubscribe_removes_handler(self, event_bus):
        def handler(event: DomainEvent):
            pass

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        assert event_bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 1
        event_bus.unsubscribe(EventType.BACKTEST_COMPLETED, handler)
        assert event_bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 0

    def test_unsubscribe_nonexistent_safe(self, event_bus):
        def handler(event: DomainEvent):
            pass

        event_bus.unsubscribe(EventType.BACKTEST_COMPLETED, handler)


class TestEventBusPublish:
    def test_publish_calls_handler(self, event_bus, domain_event):
        mock_handler = MagicMock()
        event_bus.subscribe(EventType.BACKTEST_COMPLETED, mock_handler)
        event_bus.publish(domain_event)
        mock_handler.assert_called_once_with(domain_event)

    def test_publish_multiple_handlers(self, event_bus, domain_event):
        mock1 = MagicMock()
        mock2 = MagicMock()
        event_bus.subscribe(EventType.BACKTEST_COMPLETED, mock1)
        event_bus.subscribe(EventType.BACKTEST_COMPLETED, mock2)
        event_bus.publish(domain_event)
        mock1.assert_called_once_with(domain_event)
        mock2.assert_called_once_with(domain_event)

    def test_publish_skips_async_handler(self, event_bus, domain_event):
        mock_sync = MagicMock()

        async def async_handler(event: DomainEvent):
            mock_sync()

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, async_handler)
        event_bus.publish(domain_event)
        mock_sync.assert_not_called()

    def test_publish_handler_error_does_not_block_others(self, event_bus, domain_event):
        mock_good = MagicMock()

        def bad_handler(event: DomainEvent):
            raise ValueError("handler error")

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, bad_handler)
        event_bus.subscribe(EventType.BACKTEST_COMPLETED, mock_good)
        event_bus.publish(domain_event)
        mock_good.assert_called_once_with(domain_event)

    def test_publish_no_subscribers_safe(self, event_bus, domain_event):
        event_bus.publish(domain_event)

    def test_publish_ignores_other_event_types(self, event_bus, domain_event):
        mock = MagicMock()
        event_bus.subscribe(EventType.STRATEGY_CREATED, mock)
        event_bus.publish(domain_event)
        mock.assert_not_called()


class TestEventBusApublish:
    @pytest.mark.asyncio
    async def test_apublish_calls_sync_handler(self, event_bus, domain_event):
        mock = MagicMock()
        event_bus.subscribe(EventType.BACKTEST_COMPLETED, mock)
        await event_bus.apublish(domain_event)
        mock.assert_called_once_with(domain_event)

    @pytest.mark.asyncio
    async def test_apublish_calls_async_handler(self, event_bus, domain_event):
        mock = MagicMock()

        async def async_handler(event: DomainEvent):
            mock(event)

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, async_handler)
        await event_bus.apublish(domain_event)
        mock.assert_called_once_with(domain_event)

    @pytest.mark.asyncio
    async def test_apublish_mixed_handlers(self, event_bus, domain_event):
        mock_sync = MagicMock()
        mock_async = MagicMock()

        async def async_handler(event: DomainEvent):
            mock_async(event)

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, mock_sync)
        event_bus.subscribe(EventType.BACKTEST_COMPLETED, async_handler)
        await event_bus.apublish(domain_event)
        mock_sync.assert_called_once_with(domain_event)
        mock_async.assert_called_once_with(domain_event)

    @pytest.mark.asyncio
    async def test_apublish_handler_error_does_not_block(self, event_bus, domain_event):
        mock = MagicMock()  # noqa: F841
        calls = []

        async def bad_handler(event: DomainEvent):
            calls.append("bad")
            raise ValueError("async error")

        def good_handler(event: DomainEvent):
            calls.append("good")

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, bad_handler)
        event_bus.subscribe(EventType.BACKTEST_COMPLETED, good_handler)
        await event_bus.apublish(domain_event)
        assert "bad" in calls
        assert "good" in calls


class TestEventBusClear:
    def test_clear_removes_all_handlers(self, event_bus):
        def handler(event: DomainEvent):
            pass

        event_bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        event_bus.subscribe(EventType.STRATEGY_CREATED, handler)
        event_bus.clear()
        assert event_bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 0
        assert event_bus.get_handler_count(EventType.STRATEGY_CREATED) == 0
        assert event_bus.get_stats()["registered_types"] == 0


class TestDomainEvent:
    def test_type_domain_property(self):
        event = DomainEvent(
            type=EventType.BACKTEST_COMPLETED,
            aggregate_id="bt-001",
        )
        assert event.type_domain == "quant"

    def test_type_domain_system(self):
        event = DomainEvent(
            type=EventType.USER_LOGIN,
            aggregate_id="user-1",
        )
        assert event.type_domain == "system"

    def test_str_representation(self):
        event = DomainEvent(
            type=EventType.BACKTEST_COMPLETED,
            aggregate_id="bt-001",
        )
        s = str(event)
        assert "quant.backtest_completed" in s
        assert "bt-001" in s

    def test_default_payload_empty_dict(self):
        event = DomainEvent(
            type=EventType.BACKTEST_COMPLETED,
            aggregate_id="bt-001",
        )
        assert event.payload == {}
        assert event.request_id == ""

    def test_custom_metadata(self):
        event = DomainEvent(
            type=EventType.BACKTEST_COMPLETED,
            aggregate_id="bt-001",
            metadata={"version": 1, "operator": "admin"},
        )
        assert event.metadata["version"] == 1
        assert event.metadata["operator"] == "admin"
