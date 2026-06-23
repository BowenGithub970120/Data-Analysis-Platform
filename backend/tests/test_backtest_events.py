"""测试回测领域事件 - Domain Events

覆盖 src/apps/backtest/domain/events.py。
"""

import os
import sys
from datetime import datetime
from uuid import UUID

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.src.apps.backtest.domain.events import (
    BacktestCompleted,
    BacktestFailed,
    BacktestProgress,
    BacktestStarted,
    DomainEvent,
    OrderFilled,
)


class TestDomainEvent:
    """测试 DomainEvent 基类"""

    def test_creates_with_defaults(self):
        """测试默认创建"""
        evt = DomainEvent()
        assert isinstance(evt.event_id, UUID)
        assert isinstance(evt.occurred_on, datetime)
        assert evt.event_type == "DomainEvent"

    def test_to_dict_contains_base_fields(self):
        """测试 to_dict 包含基类字段"""
        evt = DomainEvent()
        data = evt.to_dict()
        assert "event_id" in data
        assert "event_type" in data
        assert "occurred_on" in data
        assert data["event_id"] == str(evt.event_id)
        assert data["event_type"] == "DomainEvent"

    def test_event_id_unique(self):
        """测试每个事件有唯一 ID"""
        evt1 = DomainEvent()
        evt2 = DomainEvent()
        assert evt1.event_id != evt2.event_id


class TestBacktestStarted:
    """测试 BacktestStarted 事件"""

    def test_basic_creation(self):
        """测试基本创建"""
        evt = BacktestStarted(
            backtest_id=1,
            strategy_id=2,
            start_date="2024-01-01",
            end_date="2024-12-31",
        )
        assert evt.backtest_id == 1
        assert evt.strategy_id == 2
        assert evt.start_date == "2024-01-01"
        assert evt.end_date == "2024-12-31"
        assert evt.event_type == "BacktestStarted"

    def test_to_dict(self):
        """测试 to_dict"""
        evt = BacktestStarted(
            backtest_id=1,
            strategy_id=2,
            start_date="2024-01-01",
            end_date="2024-12-31",
        )
        data = evt.to_dict()
        assert data["backtest_id"] == 1
        assert data["strategy_id"] == 2
        assert data["start_date"] == "2024-01-01"
        assert data["end_date"] == "2024-12-31"
        assert "event_id" in data
        assert "occurred_on" in data

    def test_defaults(self):
        """测试默认值"""
        evt = BacktestStarted()
        assert evt.backtest_id == 0
        assert evt.strategy_id == 0
        assert evt.start_date == ""
        assert evt.end_date == ""


class TestBacktestProgress:
    """测试 BacktestProgress 事件"""

    def test_basic_creation(self):
        """测试基本创建"""
        evt = BacktestProgress(
            backtest_id=1,
            progress=50.0,
            current_date="2024-06-15",
        )
        assert evt.backtest_id == 1
        assert evt.progress == 50.0
        assert evt.current_date == "2024-06-15"
        assert evt.event_type == "BacktestProgress"

    def test_to_dict(self):
        """测试 to_dict"""
        evt = BacktestProgress(backtest_id=1, progress=75.5, current_date="2024-09-01")
        data = evt.to_dict()
        assert data["backtest_id"] == 1
        assert data["progress"] == 75.5
        assert data["current_date"] == "2024-09-01"

    def test_progress_boundaries(self):
        """测试进度边界值"""
        evt0 = BacktestProgress(backtest_id=1, progress=0.0, current_date="2024-01-01")
        evt100 = BacktestProgress(backtest_id=1, progress=100.0, current_date="2024-12-31")
        assert evt0.progress == 0.0
        assert evt100.progress == 100.0


class TestBacktestCompleted:
    """测试 BacktestCompleted 事件"""

    def test_basic_creation(self):
        """测试基本创建"""
        evt = BacktestCompleted(
            backtest_id=1,
            strategy_id=2,
            total_return=0.15,
            sharpe_ratio=1.5,
            max_drawdown=0.05,
        )
        assert evt.backtest_id == 1
        assert evt.strategy_id == 2
        assert evt.total_return == 0.15
        assert evt.sharpe_ratio == 1.5
        assert evt.max_drawdown == 0.05
        assert evt.event_type == "BacktestCompleted"

    def test_to_dict(self):
        """测试 to_dict"""
        evt = BacktestCompleted(
            backtest_id=1,
            strategy_id=2,
            total_return=0.20,
            sharpe_ratio=1.8,
            max_drawdown=0.03,
        )
        data = evt.to_dict()
        assert data["total_return"] == 0.20
        assert data["sharpe_ratio"] == 1.8
        assert data["max_drawdown"] == 0.03

    def test_defaults(self):
        """测试默认值"""
        evt = BacktestCompleted()
        assert evt.total_return == 0.0
        assert evt.sharpe_ratio == 0.0
        assert evt.max_drawdown == 0.0


class TestBacktestFailed:
    """测试 BacktestFailed 事件"""

    def test_basic_creation(self):
        """测试基本创建"""
        evt = BacktestFailed(
            backtest_id=1,
            error_message="数据加载失败",
        )
        assert evt.backtest_id == 1
        assert evt.error_message == "数据加载失败"
        assert evt.event_type == "BacktestFailed"

    def test_to_dict(self):
        """测试 to_dict"""
        evt = BacktestFailed(backtest_id=1, error_message="策略执行错误")
        data = evt.to_dict()
        assert data["backtest_id"] == 1
        assert data["error_message"] == "策略执行错误"

    def test_empty_error_message(self):
        """测试空错误消息"""
        evt = BacktestFailed(backtest_id=1, error_message="")
        assert evt.error_message == ""


class TestOrderFilled:
    """测试 OrderFilled 事件"""

    def test_basic_creation(self):
        """测试基本创建"""
        evt = OrderFilled(
            backtest_id=1,
            order_id=10,
            stock_code="000001",
            side="buy",
            price=10.5,
            quantity=100,
        )
        assert evt.backtest_id == 1
        assert evt.order_id == 10
        assert evt.stock_code == "000001"
        assert evt.side == "buy"
        assert evt.price == 10.5
        assert evt.quantity == 100
        assert evt.event_type == "OrderFilled"

    def test_to_dict(self):
        """测试 to_dict"""
        evt = OrderFilled(
            backtest_id=1,
            order_id=20,
            stock_code="000002",
            side="sell",
            price=12.0,
            quantity=200,
        )
        data = evt.to_dict()
        assert data["backtest_id"] == 1
        assert data["order_id"] == 20
        assert data["stock_code"] == "000002"
        assert data["side"] == "sell"
        assert data["price"] == 12.0
        assert data["quantity"] == 200

    def test_defaults(self):
        """测试默认值"""
        evt = OrderFilled()
        assert evt.backtest_id == 0
        assert evt.order_id == 0
        assert evt.stock_code == ""
        assert evt.side == ""
        assert evt.price == 0.0
        assert evt.quantity == 0


class TestEventSerialization:
    """测试事件序列化"""

    def test_all_events_serialize_to_dict(self):
        """测试所有事件可序列化为 dict"""
        events = [
            BacktestStarted(backtest_id=1, strategy_id=1, start_date="2024-01-01", end_date="2024-12-31"),
            BacktestProgress(backtest_id=1, progress=50.0, current_date="2024-06-15"),
            BacktestCompleted(backtest_id=1, strategy_id=1, total_return=0.1, sharpe_ratio=1.0, max_drawdown=0.05),
            BacktestFailed(backtest_id=1, error_message="测试错误"),
            OrderFilled(backtest_id=1, order_id=1, stock_code="000001", side="buy", price=10.0, quantity=100),
        ]
        for evt in events:
            data = evt.to_dict()
            assert isinstance(data, dict)
            assert "event_id" in data
            assert "event_type" in data
            assert "occurred_on" in data
            # JSON 序列化测试
            import json

            json_str = json.dumps(data)
            assert isinstance(json_str, str)
