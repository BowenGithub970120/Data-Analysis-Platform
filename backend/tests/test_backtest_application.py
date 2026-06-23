"""测试回测命令处理器和查询处理器

覆盖 src/apps/backtest/application/ 的命令和查询处理。
"""

import os
import sys
from datetime import date
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.src.apps.backtest.application.command_handlers import BacktestCommandHandler
from backend.src.apps.backtest.application.commands import (
    CancelBacktestCommand,
    CreateBacktestCommand,
    OptimizeBacktestCommand,
    RunBacktestCommand,
)
from backend.src.apps.backtest.application.queries import (
    CompareBacktestsQuery,
    GetBacktestEquityCurveQuery,
    GetBacktestQuery,
    GetBacktestTradesQuery,
    ListBacktestsQuery,
)
from backend.src.apps.backtest.application.query_handlers import BacktestQueryHandler
from backend.src.apps.backtest.domain.entities import Backtest, BacktestStatus
from backend.src.apps.backtest.domain.services import BacktestService
from backend.src.apps.backtest.infrastructure.repositories import SQLAlchemyBacktestRepository


class TestCommands:
    """测试命令数据类"""

    def test_create_backtest_command(self):
        """测试创建回测命令"""
        cmd = CreateBacktestCommand(
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        assert cmd.strategy_id == 1
        assert cmd.name == "测试回测"
        assert cmd.initial_capital == 1000000.0  # 默认值
        assert cmd.commission == 0.0003  # 默认值

    def test_run_backtest_command(self):
        """测试运行回测命令"""
        cmd = RunBacktestCommand(backtest_id=1)
        assert cmd.backtest_id == 1

    def test_cancel_backtest_command(self):
        """测试取消回测命令"""
        cmd = CancelBacktestCommand(backtest_id=1)
        assert cmd.backtest_id == 1

    def test_optimize_backtest_command(self):
        """测试优化回测命令"""
        cmd = OptimizeBacktestCommand(
            backtest_id=1,
            param_grid={"fast_period": [5, 10, 15], "slow_period": [20, 30, 40]},
            optimization_metric="sharpe_ratio",
        )
        assert cmd.backtest_id == 1
        assert cmd.optimization_metric == "sharpe_ratio"


class TestQueries:
    """测试查询数据类"""

    def test_get_backtest_query(self):
        """测试获取回测详情查询"""
        query = GetBacktestQuery(backtest_id=1)
        assert query.backtest_id == 1

    def test_list_backtests_query_defaults(self):
        """测试获取回测列表查询（默认参数）"""
        query = ListBacktestsQuery()
        assert query.page == 1
        assert query.page_size == 20
        assert query.strategy_id is None
        assert query.status is None

    def test_list_backtests_query_with_filters(self):
        """测试获取回测列表查询（带过滤）"""
        query = ListBacktestsQuery(
            page=2,
            page_size=50,
            strategy_id=1,
            status="completed",
        )
        assert query.page == 2
        assert query.page_size == 50
        assert query.strategy_id == 1
        assert query.status == "completed"

    def test_get_backtest_trades_query(self):
        """测试获取回测交易记录查询"""
        query = GetBacktestTradesQuery(
            backtest_id=1,
            page=1,
            page_size=100,
            stock_code="000001.SZ",
        )
        assert query.backtest_id == 1
        assert query.stock_code == "000001.SZ"

    def test_get_backtest_equity_curve_query(self):
        """测试获取回测权益曲线查询"""
        query = GetBacktestEquityCurveQuery(backtest_id=1)
        assert query.backtest_id == 1

    def test_compare_backtests_query(self):
        """测试对比回测查询"""
        query = CompareBacktestsQuery(backtest_ids=[1, 2, 3])
        assert query.backtest_ids == [1, 2, 3]


class TestBacktestCommandHandler:
    """测试回测命令处理器"""

    @pytest.fixture
    def mock_repo(self):
        """Mock 仓储"""
        return MagicMock(spec=SQLAlchemyBacktestRepository)

    @pytest.fixture
    def mock_service(self):
        """Mock 服务"""
        return MagicMock(spec=BacktestService)

    @pytest.fixture
    def handler(self, mock_repo, mock_service):
        """创建处理器"""
        return BacktestCommandHandler(
            repository=mock_repo,
            backtest_service=mock_service,
        )

    def test_handle_create_backtest(self, handler, mock_repo, mock_service):
        """测试处理创建回测命令"""
        cmd = CreateBacktestCommand(
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.PENDING,
        )
        mock_service.create_backtest.return_value = mock_backtest
        mock_repo.save.return_value = mock_backtest

        result = handler.handle_create_backtest(cmd)

        assert result.id == 1
        mock_service.create_backtest.assert_called_once_with(
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
        )
        mock_repo.save.assert_called_once()

    def test_handle_run_backtest_success(self, handler, mock_repo, mock_service):
        """测试处理运行回测命令（成功）"""
        cmd = RunBacktestCommand(backtest_id=1)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            status=BacktestStatus.PENDING,
        )
        mock_repo.get_by_id.return_value = mock_backtest
        mock_repo.save.return_value = mock_backtest

        result = handler.handle_run_backtest(cmd)

        assert result.id == 1
        mock_service.start_backtest.assert_called_once_with(mock_backtest)
        mock_service.complete_backtest.assert_called_once()

    def test_handle_run_backtest_not_found(self, handler, mock_repo):
        """测试处理运行回测命令（回测不存在）"""
        cmd = RunBacktestCommand(backtest_id=999)
        mock_repo.get_by_id.return_value = None

        with pytest.raises(ValueError, match="回测不存在"):
            handler.handle_run_backtest(cmd)

    def test_handle_run_backtest_already_running(self, handler, mock_repo):
        """测试处理运行回测命令（已在运行）"""
        cmd = RunBacktestCommand(backtest_id=1)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            status=BacktestStatus.RUNNING,
        )
        mock_repo.get_by_id.return_value = mock_backtest

        with pytest.raises(ValueError, match="回测正在执行中"):
            handler.handle_run_backtest(cmd)

    def test_handle_cancel_backtest(self, handler, mock_repo):
        """测试处理取消回测命令"""
        cmd = CancelBacktestCommand(backtest_id=1)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.PENDING,
        )
        mock_repo.get_by_id.return_value = mock_backtest
        mock_repo.save.return_value = mock_backtest

        result = handler.handle_cancel_backtest(cmd)

        assert result.status == BacktestStatus.CANCELLED
        mock_repo.save.assert_called_once()

    def test_handle_cancel_backtest_not_found(self, handler, mock_repo):
        """测试处理取消回测命令（回测不存在）"""
        cmd = CancelBacktestCommand(backtest_id=999)
        mock_repo.get_by_id.return_value = None

        with pytest.raises(ValueError, match="回测不存在"):
            handler.handle_cancel_backtest(cmd)

    def test_handle_optimize_backtest(self, handler, mock_repo):
        """测试处理优化回测命令"""
        cmd = OptimizeBacktestCommand(
            backtest_id=1,
            param_grid={"fast_period": [5, 10]},
        )

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.COMPLETED,
        )
        mock_repo.get_by_id.return_value = mock_backtest

        result = handler.handle_optimize_backtest(cmd)

        assert result.id == 1


class TestBacktestQueryHandler:
    """测试回测查询处理器"""

    @pytest.fixture
    def mock_repo(self):
        """Mock 仓储"""
        return MagicMock(spec=SQLAlchemyBacktestRepository)

    @pytest.fixture
    def handler(self, mock_repo):
        """创建处理器"""
        return BacktestQueryHandler(repository=mock_repo)

    def test_handle_get_backtest(self, handler, mock_repo):
        """测试处理获取回测详情查询"""
        query = GetBacktestQuery(backtest_id=1)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.PENDING,
        )
        mock_repo.get_by_id.return_value = mock_backtest

        result = handler.handle_get_backtest(query)

        assert result.id == 1
        mock_repo.get_by_id.assert_called_once_with(1)

    def test_handle_get_backtest_not_found(self, handler, mock_repo):
        """测试处理获取回测详情查询（不存在）"""
        query = GetBacktestQuery(backtest_id=999)
        mock_repo.get_by_id.return_value = None

        result = handler.handle_get_backtest(query)

        assert result is None

    def test_handle_list_backtests(self, handler, mock_repo):
        """测试处理获取回测列表查询"""
        query = ListBacktestsQuery(page=1, page_size=20)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.PENDING,
        )
        mock_repo.list.return_value = ([mock_backtest], 1)

        items, total = handler.handle_list_backtests(query)

        assert len(items) == 1
        assert total == 1
        mock_repo.list.assert_called_once()

    def test_handle_list_backtests_with_status(self, handler, mock_repo):
        """测试处理获取回测列表查询（带状态过滤）"""
        query = ListBacktestsQuery(status="completed")
        mock_repo.list.return_value = ([], 0)

        handler.handle_list_backtests(query)

        call_kwargs = mock_repo.list.call_args.kwargs
        # 比较枚举的 value 而不是枚举对象
        assert call_kwargs["status"].value == "completed"

    def test_handle_list_backtests_invalid_status(self, handler, mock_repo):
        """测试处理获取回测列表查询（无效状态）"""
        query = ListBacktestsQuery(status="invalid_status")

        with pytest.raises(ValueError, match="无效的状态"):
            handler.handle_list_backtests(query)

    def test_handle_get_backtest_trades(self, handler, mock_repo):
        """测试处理获取回测交易记录查询"""
        query = GetBacktestTradesQuery(backtest_id=1)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.COMPLETED,
        )
        # 设置 result 属性
        mock_backtest.result = {
            "trades": [
                {"id": 1, "symbol": "000001.SZ", "pnl": 100},
                {"id": 2, "symbol": "000001.SZ", "pnl": -50},
                {"id": 3, "symbol": "000001.SZ", "pnl": 200},
            ]
        }
        mock_repo.get_by_id.return_value = mock_backtest

        result = handler.handle_get_backtest_trades(query)

        assert len(result) == 3

    def test_handle_get_backtest_trades_with_pagination(self, handler, mock_repo):
        """测试处理获取回测交易记录查询（分页）"""
        query = GetBacktestTradesQuery(backtest_id=1, page=2, page_size=2)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.COMPLETED,
        )
        # 设置 result 属性
        mock_backtest.result = {
            "trades": [
                {"id": 1, "symbol": "000001.SZ", "pnl": 100},
                {"id": 2, "symbol": "000001.SZ", "pnl": -50},
                {"id": 3, "symbol": "000001.SZ", "pnl": 200},
            ]
        }
        mock_repo.get_by_id.return_value = mock_backtest

        result = handler.handle_get_backtest_trades(query)

        # page=2, page_size=2 → start=2, end=4 → 只返回第3条
        assert len(result) == 1

    def test_handle_get_backtest_trades_no_result(self, handler, mock_repo):
        """测试处理获取回测交易记录查询（无结果）"""
        query = GetBacktestTradesQuery(backtest_id=1)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.PENDING,  # 无结果
        )
        mock_backtest.result = None
        mock_repo.get_by_id.return_value = mock_backtest

        result = handler.handle_get_backtest_trades(query)

        assert result == []

    def test_handle_get_backtest_equity_curve(self, handler, mock_repo):
        """测试处理获取回测权益曲线查询"""
        query = GetBacktestEquityCurveQuery(backtest_id=1)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.COMPLETED,
        )
        mock_backtest.result = {
            "equity_curve": [
                {"date": "2024-01-01", "value": 1000000},
                {"date": "2024-01-02", "value": 1010000},
            ]
        }
        mock_repo.get_by_id.return_value = mock_backtest

        result = handler.handle_get_backtest_equity_curve(query)

        assert len(result) == 2

    def test_handle_get_backtest_equity_curve_no_result(self, handler, mock_repo):
        """测试处理获取回测权益曲线查询（无结果）"""
        query = GetBacktestEquityCurveQuery(backtest_id=1)

        mock_backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.PENDING,
        )
        mock_backtest.result = None
        mock_repo.get_by_id.return_value = mock_backtest

        result = handler.handle_get_backtest_equity_curve(query)

        assert result == []

    def test_handle_compare_backtests(self, handler, mock_repo):
        """测试处理对比回测查询"""
        query = CompareBacktestsQuery(backtest_ids=[1, 2])

        mock_backtest1 = Backtest(
            id=1,
            strategy_id=1,
            name="回测1",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.COMPLETED,
            total_return=0.1,
            sharpe_ratio=1.5,
            max_drawdown=0.05,
        )
        mock_backtest2 = Backtest(
            id=2,
            strategy_id=1,
            name="回测2",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.COMPLETED,
            total_return=0.15,
            sharpe_ratio=1.8,
            max_drawdown=0.04,
        )

        def get_by_id(id_):
            if id_ == 1:
                return mock_backtest1
            elif id_ == 2:
                return mock_backtest2
            return None

        mock_repo.get_by_id.side_effect = get_by_id

        result = handler.handle_compare_backtests(query)

        assert len(result) == 2
        assert result[0]["name"] == "回测1"
        assert result[1]["name"] == "回测2"

    def test_handle_compare_backtests_partial_not_found(self, handler, mock_repo):
        """测试处理对比回测查询（部分不存在）"""
        query = CompareBacktestsQuery(backtest_ids=[1, 999])

        mock_backtest1 = Backtest(
            id=1,
            strategy_id=1,
            name="回测1",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            status=BacktestStatus.COMPLETED,
            total_return=0.1,
            sharpe_ratio=1.5,
            max_drawdown=0.05,
        )

        def get_by_id(id_):
            if id_ == 1:
                return mock_backtest1
            return None

        mock_repo.get_by_id.side_effect = get_by_id

        result = handler.handle_compare_backtests(query)

        # 只返回存在的回测
        assert len(result) == 1
        assert result[0]["name"] == "回测1"
