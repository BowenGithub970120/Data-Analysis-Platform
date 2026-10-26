"""回测模块 - 应用层测试

覆盖 backend/src/apps/backtest/application/ 下的：
- command_handlers.py (BacktestCommandHandler)
- query_handlers.py (BacktestQueryHandler)
- commands.py (命令对象)
- queries.py (查询对象)
"""

from datetime import date, datetime
from unittest.mock import MagicMock

import pytest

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

# ══════════════════════════════════════════════════════════════════════════════
# 命令对象测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCreateBacktestCommand:
    """CreateBacktestCommand 命令对象测试"""

    def test_default_values(self):
        cmd = CreateBacktestCommand(
            strategy_id=1,
            name="测试",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        assert cmd.strategy_id == 1
        assert cmd.name == "测试"
        assert cmd.start_date == date(2024, 1, 1)
        assert cmd.end_date == date(2024, 12, 31)
        assert cmd.initial_capital == 1000000.0
        assert cmd.commission == 0.0003

    def test_custom_values(self):
        cmd = CreateBacktestCommand(
            strategy_id=2,
            name="自定义",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 6, 30),
            initial_capital=500000.0,
            commission=0.0005,
        )
        assert cmd.initial_capital == 500000.0
        assert cmd.commission == 0.0005


class TestRunBacktestCommand:
    def test_construction(self):
        cmd = RunBacktestCommand(backtest_id=42)
        assert cmd.backtest_id == 42


class TestCancelBacktestCommand:
    def test_construction(self):
        cmd = CancelBacktestCommand(backtest_id=10)
        assert cmd.backtest_id == 10


class TestOptimizeBacktestCommand:
    def test_default_metric(self):
        cmd = OptimizeBacktestCommand(backtest_id=1, param_grid={"fast": [5, 10]})
        assert cmd.optimization_metric == "sharpe_ratio"

    def test_custom_metric(self):
        cmd = OptimizeBacktestCommand(
            backtest_id=1,
            param_grid={"fast": [5, 10]},
            optimization_metric="max_drawdown",
        )
        assert cmd.optimization_metric == "max_drawdown"


# ══════════════════════════════════════════════════════════════════════════════
# 查询对象测试
# ══════════════════════════════════════════════════════════════════════════════


class TestListBacktestsQuery:
    def test_defaults(self):
        q = ListBacktestsQuery()
        assert q.page == 1
        assert q.page_size == 20
        assert q.strategy_id is None
        assert q.status is None

    def test_custom(self):
        q = ListBacktestsQuery(page=2, page_size=50, strategy_id=5, status="completed")
        assert q.page == 2
        assert q.page_size == 50
        assert q.strategy_id == 5
        assert q.status == "completed"


class TestGetBacktestTradesQuery:
    def test_defaults(self):
        q = GetBacktestTradesQuery(backtest_id=1)
        assert q.backtest_id == 1
        assert q.page == 1
        assert q.page_size == 50
        assert q.stock_code is None


class TestQueries:
    def test_get_backtest_query(self):
        q = GetBacktestQuery(backtest_id=5)
        assert q.backtest_id == 5

    def test_get_equity_curve_query(self):
        q = GetBacktestEquityCurveQuery(backtest_id=3)
        assert q.backtest_id == 3

    def test_compare_backtests_query(self):
        q = CompareBacktestsQuery(backtest_ids=[1, 2, 3])
        assert q.backtest_ids == [1, 2, 3]


# ══════════════════════════════════════════════════════════════════════════════
# BacktestCommandHandler 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestBacktestCommandHandler:
    """BacktestCommandHandler 命令处理器测试"""

    @pytest.fixture
    def mock_repo(self):
        """Mock 仓储"""
        repo = MagicMock()
        repo.save = MagicMock(side_effect=lambda bt: bt)
        return repo

    @pytest.fixture
    def service(self):
        return BacktestService()

    @pytest.fixture
    def handler(self, mock_repo, service):
        return BacktestCommandHandler(repository=mock_repo, backtest_service=service)

    # ── handle_create_backtest ─────────────────────────────────

    def test_handle_create_backtest(self, handler, mock_repo):
        """创建回测命令应调用 service.create_backtest 并保存"""
        cmd = CreateBacktestCommand(
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=500000.0,
            commission=0.0005,
        )
        result = handler.handle_create_backtest(cmd)

        assert result.strategy_id == 1
        assert result.name == "测试回测"
        assert result.initial_capital == 500000.0
        assert result.commission == 0.0005
        assert result.status == BacktestStatus.PENDING
        mock_repo.save.assert_called_once()

    def test_handle_create_backtest_default_capital(self, handler):
        """默认初始资金"""
        cmd = CreateBacktestCommand(
            strategy_id=1,
            name="默认",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        result = handler.handle_create_backtest(cmd)
        assert result.initial_capital == 1000000.0
        assert result.commission == 0.0003

    # ── handle_run_backtest ────────────────────────────────────

    def test_handle_run_backtest_success(self, handler, mock_repo, monkeypatch):
        """运行回测：委托真实引擎并用引擎返回的结果完成回测"""
        bt = Backtest(id=1, name="测试", initial_capital=1000000.0)
        mock_repo.get_by_id = MagicMock(return_value=bt)

        def _mock_start(b):
            b.start()
            return b

        def _mock_complete(b, result):
            b.status = BacktestStatus.COMPLETED
            b.completed_at = datetime.now()
            b.result = result
            return b

        handler._backtest_service.start_backtest = MagicMock(side_effect=_mock_start)
        handler._backtest_service.complete_backtest = MagicMock(side_effect=_mock_complete)

        # 拦截真实引擎调用（避免真跑 backtrader）
        engine_calls = []

        def _fake_execute(request):
            engine_calls.append(request)
            return {"summary": {"total_return": 0.1234, "sharpe_ratio": 1.21, "max_drawdown": 0.05}}

        monkeypatch.setattr(
            "backend.src.apps.backtest.infrastructure.backtest_execution.execute_backtest_sync",
            _fake_execute,
        )

        cmd = RunBacktestCommand(backtest_id=1, symbol="000001.SZ", strategy="MACross")
        result = handler.handle_run_backtest(cmd)

        assert result.status == BacktestStatus.COMPLETED
        assert result.completed_at is not None
        # save 被调用至少 2 次（start 和 complete）
        assert mock_repo.save.call_count >= 2
        # 真实引擎被调用了一次，且收到的是调用方给的策略与标的
        assert len(engine_calls) == 1
        assert engine_calls[0].symbol == "000001.SZ"
        assert engine_calls[0].strategy == "MACross"

    def test_handle_run_backtest_without_strategy_is_rejected(self, handler, mock_repo):
        """缺执行参数时必须明确拒绝，且**不得产生任何回测结果**（Q-P0.7 删臆造）"""
        bt = Backtest(id=1, name="测试")
        mock_repo.get_by_id = MagicMock(return_value=bt)
        handler._backtest_service = MagicMock()

        cmd = RunBacktestCommand(backtest_id=1)
        result = handler.handle_run_backtest(cmd)

        # 回测被标记为失败，而不是"完成"
        handler._backtest_service.fail_backtest.assert_called_once()
        handler._backtest_service.complete_backtest.assert_not_called()
        assert result.result is None or "error" in (result.result or {})

    def test_handle_run_backtest_not_found(self, handler, mock_repo):
        """回测不存在时抛出 ValueError"""
        mock_repo.get_by_id = MagicMock(return_value=None)
        cmd = RunBacktestCommand(backtest_id=999)
        with pytest.raises(ValueError, match="回测不存在"):
            handler.handle_run_backtest(cmd)

    def test_handle_run_backtest_already_running(self, handler, mock_repo):
        """正在运行的回测不能重复运行"""
        bt = Backtest(id=1, name="测试")
        bt.start()
        mock_repo.get_by_id = MagicMock(return_value=bt)

        cmd = RunBacktestCommand(backtest_id=1)
        with pytest.raises(ValueError, match="回测正在执行中"):
            handler.handle_run_backtest(cmd)

    def test_handle_run_backtest_failure_path(self, handler, mock_repo):
        """运行回测时发生异常应标记为 FAILED"""
        bt = Backtest(id=1, name="测试")
        mock_repo.get_by_id = MagicMock(return_value=bt)

        # mock service.complete_backtest 抛异常
        handler._backtest_service = MagicMock()
        handler._backtest_service.start_backtest = MagicMock()
        handler._backtest_service.complete_backtest = MagicMock(side_effect=RuntimeError("引擎错误"))
        handler._backtest_service.fail_backtest = MagicMock()

        cmd = RunBacktestCommand(backtest_id=1)
        result = handler.handle_run_backtest(cmd)

        # fail_backtest 被调用
        handler._backtest_service.fail_backtest.assert_called_once()
        # 但 bt 实体状态已被 service 修改
        assert result is bt

    # ── handle_cancel_backtest ─────────────────────────────────

    def test_handle_cancel_backtest(self, handler, mock_repo):
        """取消回测"""
        bt = Backtest(id=1, name="测试")
        mock_repo.get_by_id = MagicMock(return_value=bt)

        cmd = CancelBacktestCommand(backtest_id=1)
        result = handler.handle_cancel_backtest(cmd)

        assert result.status == BacktestStatus.CANCELLED
        mock_repo.save.assert_called_once_with(bt)

    def test_handle_cancel_backtest_not_found(self, handler, mock_repo):
        """取消不存在的回测"""
        mock_repo.get_by_id = MagicMock(return_value=None)
        cmd = CancelBacktestCommand(backtest_id=999)
        with pytest.raises(ValueError, match="回测不存在"):
            handler.handle_cancel_backtest(cmd)

    # ── handle_optimize_backtest ───────────────────────────────

    def test_handle_optimize_backtest(self, handler, mock_repo, monkeypatch):
        """优化回测：委托真实优化器（Q-P0.7：不再是空实现）"""
        bt = Backtest(id=1, name="测试")
        mock_repo.get_by_id = MagicMock(return_value=bt)

        optimize_calls = []

        def _fake_optimize(body):
            optimize_calls.append(body)
            return {"best_params": {"fast": 10}, "objective": "sharpe_ratio"}

        monkeypatch.setattr(
            "backend.src.apps.backtest.infrastructure.backtest_execution.build_optimization_results",
            _fake_optimize,
        )

        cmd = OptimizeBacktestCommand(
            backtest_id=1,
            param_grid={"fast": [5, 10, 20]},
            symbol="000001.SZ",
            strategy="MACross",
        )
        result = handler.handle_optimize_backtest(cmd)

        assert result is bt
        assert len(optimize_calls) == 1
        assert optimize_calls[0].param_grid == {"fast": [5, 10, 20]}

    def test_handle_optimize_backtest_without_strategy_is_rejected(self, handler, mock_repo):
        """缺执行参数时必须明确拒绝，不再返回"什么都没做"的回测对象"""
        bt = Backtest(id=1, name="测试")
        mock_repo.get_by_id = MagicMock(return_value=bt)

        cmd = OptimizeBacktestCommand(backtest_id=1, param_grid={"fast": [5, 10, 20]})
        with pytest.raises(ValueError, match="缺少策略或标的"):
            handler.handle_optimize_backtest(cmd)

    def test_handle_optimize_backtest_not_found(self, handler, mock_repo):
        """优化不存在的回测"""
        mock_repo.get_by_id = MagicMock(return_value=None)
        cmd = OptimizeBacktestCommand(backtest_id=999, param_grid={})
        with pytest.raises(ValueError, match="回测不存在"):
            handler.handle_optimize_backtest(cmd)


# ══════════════════════════════════════════════════════════════════════════════
# BacktestQueryHandler 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestBacktestQueryHandler:
    """BacktestQueryHandler 查询处理器测试"""

    @pytest.fixture
    def mock_repo(self):
        return MagicMock()

    @pytest.fixture
    def handler(self, mock_repo):
        return BacktestQueryHandler(repository=mock_repo)

    # ── handle_get_backtest ────────────────────────────────────

    def test_handle_get_backtest_found(self, handler, mock_repo):
        bt = Backtest(id=1, name="测试")
        mock_repo.get_by_id = MagicMock(return_value=bt)

        result = handler.handle_get_backtest(GetBacktestQuery(backtest_id=1))
        assert result is bt
        mock_repo.get_by_id.assert_called_once_with(1)

    def test_handle_get_backtest_not_found(self, handler, mock_repo):
        mock_repo.get_by_id = MagicMock(return_value=None)
        result = handler.handle_get_backtest(GetBacktestQuery(backtest_id=999))
        assert result is None

    # ── handle_list_backtests ──────────────────────────────────

    def test_handle_list_backtests_basic(self, handler, mock_repo):
        items = [Backtest(id=1, name="A"), Backtest(id=2, name="B")]
        mock_repo.list = MagicMock(return_value=(items, 2))

        result = handler.handle_list_backtests(ListBacktestsQuery(page=1, page_size=20))
        assert result[0] == items
        assert result[1] == 2
        mock_repo.list.assert_called_once_with(page=1, page_size=20, strategy_id=None, status=None)

    def test_handle_list_backtests_with_status_filter(self, handler, mock_repo):
        """状态过滤：字符串转枚举"""
        mock_repo.list = MagicMock(return_value=([], 0))
        handler.handle_list_backtests(ListBacktestsQuery(status="completed"))

        _, kwargs = mock_repo.list.call_args
        assert kwargs["status"] == BacktestStatus.COMPLETED

    def test_handle_list_backtests_invalid_status_raises(self, handler, mock_repo):
        """无效状态字符串抛 ValueError"""
        with pytest.raises(ValueError, match="无效的状态"):
            handler.handle_list_backtests(ListBacktestsQuery(status="invalid_status"))

    def test_handle_list_backtests_with_strategy_filter(self, handler, mock_repo):
        mock_repo.list = MagicMock(return_value=([], 0))
        handler.handle_list_backtests(ListBacktestsQuery(strategy_id=5, status="running"))

        _, kwargs = mock_repo.list.call_args
        assert kwargs["strategy_id"] == 5
        assert kwargs["status"] == BacktestStatus.RUNNING

    # ── handle_get_backtest_trades ─────────────────────────────

    def test_handle_get_backtest_trades_with_data(self, handler, mock_repo):
        """获取交易记录：分页正确"""
        trades = [{"id": i, "symbol": "000001.SZ"} for i in range(100)]
        bt = Backtest(id=1, name="测试")
        bt.result = {"trades": trades}
        mock_repo.get_by_id = MagicMock(return_value=bt)

        query = GetBacktestTradesQuery(backtest_id=1, page=2, page_size=10)
        result = handler.handle_get_backtest_trades(query)
        assert len(result) == 10
        assert result[0]["id"] == 10  # 第二页从 index 10 开始

    def test_handle_get_backtest_trades_no_result(self, handler, mock_repo):
        """无 result 时返回空列表"""
        bt = Backtest(id=1, name="测试")
        mock_repo.get_by_id = MagicMock(return_value=bt)

        result = handler.handle_get_backtest_trades(GetBacktestTradesQuery(backtest_id=1))
        assert result == []

    def test_handle_get_backtest_trades_backtest_not_found(self, handler, mock_repo):
        """回测不存在时返回空列表"""
        mock_repo.get_by_id = MagicMock(return_value=None)
        result = handler.handle_get_backtest_trades(GetBacktestTradesQuery(backtest_id=999))
        assert result == []

    def test_handle_get_backtest_trades_empty_trades(self, handler, mock_repo):
        """result 中无 trades 键"""
        bt = Backtest(id=1, name="测试")
        bt.result = {"summary": {}}
        mock_repo.get_by_id = MagicMock(return_value=bt)

        result = handler.handle_get_backtest_trades(GetBacktestTradesQuery(backtest_id=1))
        assert result == []

    def test_handle_get_backtest_trades_pagination_edge(self, handler, mock_repo):
        """分页边界：请求超出范围返回空"""
        trades = [{"id": i} for i in range(5)]
        bt = Backtest(id=1, name="测试")
        bt.result = {"trades": trades}
        mock_repo.get_by_id = MagicMock(return_value=bt)

        result = handler.handle_get_backtest_trades(GetBacktestTradesQuery(backtest_id=1, page=10, page_size=50))
        assert result == []

    # ── handle_get_backtest_equity_curve ───────────────────────

    def test_handle_get_equity_curve_with_data(self, handler, mock_repo):
        curve = [{"date": "2024-01-01", "value": 1.0}, {"date": "2024-01-02", "value": 1.01}]
        bt = Backtest(id=1, name="测试")
        bt.result = {"equity_curve": curve}
        mock_repo.get_by_id = MagicMock(return_value=bt)

        result = handler.handle_get_backtest_equity_curve(GetBacktestEquityCurveQuery(backtest_id=1))
        assert result == curve

    def test_handle_get_equity_curve_no_result(self, handler, mock_repo):
        bt = Backtest(id=1, name="测试")
        mock_repo.get_by_id = MagicMock(return_value=bt)

        result = handler.handle_get_backtest_equity_curve(GetBacktestEquityCurveQuery(backtest_id=1))
        assert result == []

    def test_handle_get_equity_curve_not_found(self, handler, mock_repo):
        mock_repo.get_by_id = MagicMock(return_value=None)
        result = handler.handle_get_backtest_equity_curve(GetBacktestEquityCurveQuery(backtest_id=999))
        assert result == []

    def test_handle_get_equity_curve_missing_key(self, handler, mock_repo):
        """result 中无 equity_curve 键"""
        bt = Backtest(id=1, name="测试")
        bt.result = {"summary": {}}
        mock_repo.get_by_id = MagicMock(return_value=bt)

        result = handler.handle_get_backtest_equity_curve(GetBacktestEquityCurveQuery(backtest_id=1))
        assert result == []

    # ── handle_compare_backtests ───────────────────────────────

    def test_handle_compare_backtests_all_found(self, handler, mock_repo):
        bt1 = Backtest(id=1, name="A", total_return=0.1, sharpe_ratio=1.2, max_drawdown=0.05)
        bt2 = Backtest(id=2, name="B", total_return=0.15, sharpe_ratio=1.5, max_drawdown=0.08)
        mock_repo.get_by_id = MagicMock(side_effect=lambda bid: bt1 if bid == 1 else bt2)

        result = handler.handle_compare_backtests(CompareBacktestsQuery(backtest_ids=[1, 2]))
        assert len(result) == 2
        assert result[0]["id"] == 1
        assert result[0]["name"] == "A"
        assert result[0]["total_return"] == 0.1
        assert result[0]["sharpe_ratio"] == 1.2
        assert result[0]["max_drawdown"] == 0.05
        assert result[1]["id"] == 2

    def test_handle_compare_backtests_partial_found(self, handler, mock_repo):
        """部分回测不存在时只返回存在的"""
        bt1 = Backtest(id=1, name="A")
        mock_repo.get_by_id = MagicMock(side_effect=lambda bid: bt1 if bid == 1 else None)

        result = handler.handle_compare_backtests(CompareBacktestsQuery(backtest_ids=[1, 999]))
        assert len(result) == 1
        assert result[0]["id"] == 1

    def test_handle_compare_backtests_none_found(self, handler, mock_repo):
        mock_repo.get_by_id = MagicMock(return_value=None)
        result = handler.handle_compare_backtests(CompareBacktestsQuery(backtest_ids=[1, 2, 3]))
        assert result == []

    def test_handle_compare_backtests_empty_list(self, handler, mock_repo):
        result = handler.handle_compare_backtests(CompareBacktestsQuery(backtest_ids=[]))
        assert result == []
        mock_repo.get_by_id.assert_not_called()
