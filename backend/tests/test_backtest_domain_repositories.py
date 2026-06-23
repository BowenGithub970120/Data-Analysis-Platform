"""测试内存仓储 - InMemoryBacktestRepository / InMemoryOrderRepository

覆盖 src/apps/backtest/domain/repositories.py 的内存实现。
"""

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.src.apps.backtest.domain.entities import (
    Backtest,
    BacktestStatus,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
)
from backend.src.apps.backtest.domain.repositories import (
    InMemoryBacktestRepository,
    InMemoryOrderRepository,
)


class TestInMemoryBacktestRepository:
    """测试 InMemoryBacktestRepository"""

    @pytest.fixture
    def repo(self):
        return InMemoryBacktestRepository()

    @pytest.fixture
    def sample_backtest(self):
        return Backtest(
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
            status=BacktestStatus.PENDING,
        )

    # ── save ────────────────────────────────────────────────────────

    def test_save_new_backtest(self, repo, sample_backtest):
        """测试保存新回测"""
        result = repo.save(sample_backtest)
        assert result.id is not None
        assert sample_backtest.id == 1
        assert sample_backtest.name in [b.name for b in repo._store.values()]

    def test_save_existing_backtest(self, repo, sample_backtest):
        """测试保存已存在的回测"""
        repo.save(sample_backtest)
        sample_backtest.name = "更新后的名称"
        repo.save(sample_backtest)
        assert repo._store[1].name == "更新后的名称"

    def test_save_multiple_backtests_increments_id(self, repo, sample_backtest):
        """测试保存多个回测 ID 递增"""
        repo.save(sample_backtest)
        b2 = Backtest(
            strategy_id=1,
            name="回测2",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
        )
        repo.save(b2)
        b3 = Backtest(
            strategy_id=1,
            name="回测3",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
        )
        repo.save(b3)
        assert sample_backtest.id == 1
        assert b2.id == 2
        assert b3.id == 3

    # ── get_by_id ──────────────────────────────────────────────────

    def test_get_by_id_found(self, repo, sample_backtest):
        """测试通过 ID 获取回测（存在）"""
        repo.save(sample_backtest)
        result = repo.get_by_id(1)
        assert result is not None
        assert result.id == 1

    def test_get_by_id_not_found(self, repo):
        """测试通过 ID 获取回测（不存在）"""
        result = repo.get_by_id(999)
        assert result is None

    # ── list ───────────────────────────────────────────────────────

    def test_list_empty(self, repo):
        """测试列表查询（空）"""
        items, total = repo.list()
        assert items == []
        assert total == 0

    def test_list_no_filters(self, repo, sample_backtest):
        """测试列表查询（无过滤）"""
        repo.save(sample_backtest)
        items, total = repo.list()
        assert len(items) == 1
        assert total == 1

    def test_list_with_strategy_filter(self, repo):
        """测试列表查询（按策略过滤）"""
        for i in range(3):
            b = Backtest(
                strategy_id=i,
                name=f"回测{i}",
                start_date=date(2024, 1, 1),
                end_date=date(2024, 12, 31),
                initial_capital=1000000.0,
                commission=0.0003,
            )
            repo.save(b)
        items, total = repo.list(strategy_id=1)
        assert total == 1
        assert items[0].strategy_id == 1

    def test_list_with_status_filter(self, repo):
        """测试列表查询（按状态过滤）"""
        for i, status in enumerate([BacktestStatus.PENDING, BacktestStatus.RUNNING, BacktestStatus.PENDING]):
            b = Backtest(
                strategy_id=1,
                name=f"回测{i}",
                start_date=date(2024, 1, 1),
                end_date=date(2024, 12, 31),
                initial_capital=1000000.0,
                commission=0.0003,
                status=status,
            )
            repo.save(b)
        items, total = repo.list(status=BacktestStatus.PENDING)
        assert total == 2

    def test_list_with_pagination(self, repo):
        """测试列表查询（分页）"""
        for i in range(5):
            b = Backtest(
                strategy_id=1,
                name=f"回测{i}",
                start_date=date(2024, 1, 1),
                end_date=date(2024, 12, 31),
                initial_capital=1000000.0,
                commission=0.0003,
            )
            repo.save(b)
        items, total = repo.list(page=2, page_size=2)
        assert len(items) == 2
        assert total == 5

    def test_list_combined_filters(self, repo):
        """测试列表查询（组合过滤）"""
        for i, (sid, status) in enumerate(
            [(1, BacktestStatus.PENDING), (1, BacktestStatus.RUNNING), (2, BacktestStatus.PENDING)]
        ):
            b = Backtest(
                strategy_id=sid,
                name=f"回测{i}",
                start_date=date(2024, 1, 1),
                end_date=date(2024, 12, 31),
                initial_capital=1000000.0,
                commission=0.0003,
                status=status,
            )
            repo.save(b)
        items, total = repo.list(strategy_id=1, status=BacktestStatus.PENDING)
        assert total == 1

    # ── delete ─────────────────────────────────────────────────────

    def test_delete_found(self, repo, sample_backtest):
        """测试删除回测（存在）"""
        repo.save(sample_backtest)
        result = repo.delete(1)
        assert result is True
        assert 1 not in repo._store

    def test_delete_not_found(self, repo):
        """测试删除回测（不存在）"""
        result = repo.delete(999)
        assert result is False

    # ── update_status ──────────────────────────────────────────────

    def test_update_status_found(self, repo, sample_backtest):
        """测试更新状态（存在）"""
        repo.save(sample_backtest)
        result = repo.update_status(1, BacktestStatus.COMPLETED)
        assert result is True
        assert repo._store[1].status == BacktestStatus.COMPLETED

    def test_update_status_not_found(self, repo):
        """测试更新状态（不存在）"""
        result = repo.update_status(999, BacktestStatus.COMPLETED)
        assert result is False


class TestInMemoryOrderRepository:
    """测试 InMemoryOrderRepository"""

    @pytest.fixture
    def repo(self):
        return InMemoryOrderRepository()

    @pytest.fixture
    def sample_order(self):
        return Order(
            backtest_id=1,
            stock_code="000001",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            price=10.0,
            quantity=100,
            status=OrderStatus.PENDING,
        )

    # ── save ───────────────────────────────────────────────────────

    def test_save_new_order(self, repo, sample_order):
        """测试保存新订单"""
        result = repo.save(sample_order)
        assert result.id is not None
        assert sample_order.id == 1

    def test_save_existing_order(self, repo, sample_order):
        """测试保存已存在的订单"""
        repo.save(sample_order)
        sample_order.status = OrderStatus.FILLED
        repo.save(sample_order)
        assert repo._store[1].status == OrderStatus.FILLED

    # ── get_by_id ──────────────────────────────────────────────────

    def test_get_by_id_found(self, repo, sample_order):
        """测试通过 ID 获取订单（存在）"""
        repo.save(sample_order)
        result = repo.get_by_id(1)
        assert result is not None
        assert result.id == 1

    def test_get_by_id_not_found(self, repo):
        """测试通过 ID 获取订单（不存在）"""
        result = repo.get_by_id(999)
        assert result is None

    # ── list_by_backtest ───────────────────────────────────────────

    def test_list_by_backtest_empty(self, repo):
        """测试查询回测关联订单（空）"""
        items, total = repo.list_by_backtest(1)
        assert items == []
        assert total == 0

    def test_list_by_backtest_with_orders(self, repo):
        """测试查询回测关联订单"""
        for bt_id in [1, 1, 2]:
            o = Order(
                backtest_id=bt_id,
                stock_code="000001",
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                price=10.0,
                quantity=100,
                status=OrderStatus.PENDING,
            )
            repo.save(o)
        items, total = repo.list_by_backtest(1)
        assert total == 2
        assert all(o.backtest_id == 1 for o in items)

    def test_list_by_backtest_with_stock_filter(self, repo):
        """测试查询回测关联订单（按股票过滤）"""
        for code in ["000001", "000001", "000002"]:
            o = Order(
                backtest_id=1,
                stock_code=code,
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                price=10.0,
                quantity=100,
                status=OrderStatus.PENDING,
            )
            repo.save(o)
        items, total = repo.list_by_backtest(1, stock_code="000001")
        assert total == 2
        assert all(o.stock_code == "000001" for o in items)

    def test_list_by_backtest_pagination(self, repo):
        """测试查询回测关联订单（分页）"""
        for _ in range(5):
            o = Order(
                backtest_id=1,
                stock_code="000001",
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                price=10.0,
                quantity=100,
                status=OrderStatus.PENDING,
            )
            repo.save(o)
        items, total = repo.list_by_backtest(1, page=2, page_size=2)
        assert len(items) == 2
        assert total == 5
