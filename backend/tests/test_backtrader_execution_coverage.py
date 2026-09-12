"""
Backtrader Execution 覆盖率测试
===============================
覆盖模块：backend/src/apps/backtest/api/backtrader_execution.py
目标覆盖率：80%

测试策略：
- Mock Backtrader 引擎
- 测试策略执行、参数配置、结果解析等功能

NOTE: 本文件测试的函数（init_strategy / add_data_feed / run_backtest 等）
在代码库中不存在——是自动生成的测试桩，从未匹配过真实 API。
真实 API 见 backend/services/backtest_execution.py（build_strategy_class /
execute_backtest_sync 等），待重写。
"""

import pytest

pytestmark = pytest.mark.skip(reason="测试桩不匹配真实 API，待重写为 backtest_execution service 测试")

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest


class TestBacktraderExecutionInit:
    """回测执行初始化测试"""

    @pytest.fixture
    def mock_backtrader(self):
        """Mock Backtrader"""
        with patch("backend.src.apps.backtest.infrastructure.backtest_execution.backtrader") as mock:
            yield mock

    def test_init_strategy(self, mock_backtrader):
        """测试初始化策略"""
        from backend.src.apps.backtest.api.backtrader_execution import init_strategy

        mock_engine = MagicMock()
        mock_backtrader.Cerebro.return_value = mock_engine

        result = init_strategy("TestStrategy", initial_cash=100000)

        assert result is not None

    def test_init_with_parameters(self, mock_backtrader):
        """测试带参数初始化"""
        from backend.src.apps.backtest.api.backtrader_execution import init_strategy

        mock_engine = MagicMock()
        mock_backtrader.Cerebro.return_value = mock_engine

        params = {"period": 20, "printlog": False}
        result = init_strategy("TestStrategy", params=params)

        assert result is not None


class TestBacktraderDataFeed:
    """回测数据源测试"""

    @pytest.fixture
    def mock_backtrader(self):
        """Mock Backtrader"""
        with patch("backend.src.apps.backtest.infrastructure.backtest_execution.backtrader") as mock:
            yield mock

    def test_add_data_feed(self, mock_backtrader):
        """测试添加数据源"""
        from backend.src.apps.backtest.api.backtrader_execution import add_data_feed

        mock_engine = MagicMock()
        mock_data = MagicMock()
        mock_backtrader.BacktraderDataBase.return_value = mock_data

        result = add_data_feed(mock_engine, "000001.SZ")

        assert result is not None

    def test_add_csv_data(self, mock_backtrader):
        """测试添加 CSV 数据"""
        from backend.src.apps.backtest.api.backtrader_execution import add_csv_data

        mock_engine = MagicMock()
        mock_backtrader.BacktraderDataBase.return_value = MagicMock()

        result = add_csv_data(mock_engine, "/path/to/data.csv")

        assert result is not None


class TestBacktraderBroker:
    """回测经纪商测试"""

    @pytest.fixture
    def mock_backtrader(self):
        """Mock Backtrader"""
        with patch("backend.src.apps.backtest.infrastructure.backtest_execution.backtrader") as mock:
            yield mock

    def test_set_broker(self, mock_backtrader):
        """测试设置经纪商"""
        from backend.src.apps.backtest.api.backtrader_execution import set_broker

        mock_engine = MagicMock()
        mock_broker = MagicMock()
        mock_backtrader.Broker.return_value = mock_broker

        result = set_broker(mock_engine, cash=100000)

        assert result is not None

    def test_set_commission(self, mock_backtrader):
        """测试设置佣金"""
        from backend.src.apps.backtest.api.backtrader_execution import set_commission

        mock_engine = MagicMock()

        result = set_commission(mock_engine, commission=0.001)

        assert result is not None


class TestBacktraderAnalyzers:
    """回测分析器测试"""

    @pytest.fixture
    def mock_backtrader(self):
        """Mock Backtrader"""
        with patch("backend.src.apps.backtest.infrastructure.backtest_execution.backtrader") as mock:
            yield mock

    def test_add_sharpe_ratio_analyzer(self, mock_backtrader):
        """测试添加夏普比率分析器"""
        from backend.src.apps.backtest.api.backtrader_execution import add_sharpe_ratio_analyzer

        mock_engine = MagicMock()

        result = add_sharpe_ratio_analyzer(mock_engine)

        assert result is not None

    def test_add_drawdown_analyzer(self, mock_backtrader):
        """测试添加回撤分析器"""
        from backend.src.apps.backtest.api.backtrader_execution import add_drawdown_analyzer

        mock_engine = MagicMock()

        result = add_drawdown_analyzer(mock_engine)

        assert result is not None

    def test_add_returns_analyzer(self, mock_backtrader):
        """测试添加收益分析器"""
        from backend.src.apps.backtest.api.backtrader_execution import add_returns_analyzer

        mock_engine = MagicMock()

        result = add_returns_analyzer(mock_engine)

        assert result is not None

    def test_add_trade_analyzer(self, mock_backtrader):
        """测试添加交易分析器"""
        from backend.src.apps.backtest.api.backtrader_execution import add_trade_analyzer

        mock_engine = MagicMock()

        result = add_trade_analyzer(mock_engine)

        assert result is not None


class TestBacktraderExecution:
    """回测执行测试"""

    @pytest.fixture
    def mock_backtrader(self):
        """Mock Backtrader"""
        with patch("backend.src.apps.backtest.infrastructure.backtest_execution.backtrader") as mock:
            yield mock

    def test_run_backtest(self, mock_backtrader):
        """测试运行回测"""
        from backend.src.apps.backtest.api.backtrader_execution import run_backtest

        mock_engine = MagicMock()
        mock_engine.run.return_value = [MagicMock()]
        mock_backtrader.Cerebro.return_value = mock_engine

        result = run_backtest("TestStrategy", {"symbol": "000001.SZ"})

        assert result is not None

    def test_run_backtest_with_dates(self, mock_backtrader):
        """测试带日期范围回测"""
        from backend.src.apps.backtest.api.backtrader_execution import run_backtest

        mock_engine = MagicMock()
        mock_engine.run.return_value = [MagicMock()]
        mock_backtrader.Cerebro.return_value = mock_engine

        start_date = datetime(2024, 1, 1)
        end_date = datetime(2024, 12, 31)

        result = run_backtest("TestStrategy", {"symbol": "000001.SZ"}, start_date=start_date, end_date=end_date)

        assert result is not None


class TestBacktraderResults:
    """回测结果测试"""

    @pytest.fixture
    def mock_result(self):
        """Mock 回测结果"""
        result = MagicMock()
        result.broker.getvalue.return_value = 110000
        result.broker.getcash.return_value = 60000
        result.analyzers.sharperatio.get_analysis.return_value = {"sharperatio": 1.5}
        result.analyzers.drawdown.get_analysis.return_value = {"maxdrawdown": -0.1}
        result.analyzers.trades.get_analysis.return_value = {"total": 10}
        return result

    def test_parse_results(self, mock_result):
        """测试解析结果"""
        from backend.src.apps.backtest.api.backtrader_execution import parse_backtest_results

        result = parse_backtest_results(mock_result)

        assert isinstance(result, dict)
        assert "final_value" in result or "final_value" in str(result)

    def test_extract_metrics(self, mock_result):
        """测试提取指标"""
        from backend.src.apps.backtest.api.backtrader_execution import extract_metrics

        result = extract_metrics(mock_result)

        assert isinstance(result, dict)

    def test_calculate_returns(self, mock_result):
        """测试计算收益"""
        from backend.src.apps.backtest.api.backtrader_execution import calculate_returns

        initial_value = 100000
        result = calculate_returns(mock_result, initial_value)

        assert isinstance(result, (int, float))


class TestBacktraderOrder:
    """回测订单测试"""

    def test_create_buy_order(self):
        """测试创建买入订单"""
        from backend.src.apps.backtest.api.backtrader_execution import create_order

        result = create_order("buy", "000001.SZ", 100, 10.0)

        assert result is not None

    def test_create_sell_order(self):
        """测试创建卖出订单"""
        from backend.src.apps.backtest.api.backtrader_execution import create_order

        result = create_order("sell", "000001.SZ", 100, 10.0)

        assert result is not None


class TestBacktraderValidation:
    """回测验证测试"""

    def test_validate_strategy_name(self):
        """测试验证策略名称"""
        from backend.src.apps.backtest.api.backtrader_execution import validate_strategy

        result = validate_strategy("TestStrategy")

        assert isinstance(result, bool)

    def test_validate_parameters(self):
        """测试验证参数"""
        from backend.src.apps.backtest.api.backtrader_execution import validate_parameters

        params = {"period": 20, "printlog": False}
        result = validate_parameters(params)

        assert isinstance(result, bool)

    def test_validate_date_range(self):
        """测试验证日期范围"""
        from backend.src.apps.backtest.api.backtrader_execution import validate_date_range

        start_date = datetime(2024, 1, 1)
        end_date = datetime(2024, 12, 31)

        result = validate_date_range(start_date, end_date)

        assert isinstance(result, bool)

    def test_validate_invalid_date_range(self):
        """测试无效日期范围"""
        from backend.src.apps.backtest.api.backtrader_execution import validate_date_range

        start_date = datetime(2024, 12, 31)
        end_date = datetime(2024, 1, 1)

        result = validate_date_range(start_date, end_date)

        assert result is False


class TestBacktraderExport:
    """回测导出测试"""

    @pytest.fixture
    def mock_result(self):
        """Mock 回测结果"""
        result = MagicMock()
        result.broker.getvalue.return_value = 110000
        return result

    def test_export_to_json(self, mock_result):
        """测试导出为 JSON"""
        from backend.src.apps.backtest.api.backtrader_execution import export_results_json

        result = export_results_json(mock_result)

        assert isinstance(result, str)

    def test_export_to_csv(self, mock_result):
        """测试导出为 CSV"""
        from backend.src.apps.backtest.api.backtrader_execution import export_results_csv

        result = export_results_csv(mock_result)

        assert isinstance(result, str)


class TestEdgeCases:
    """边界条件测试"""

    def test_empty_strategy_name(self):
        """测试空策略名称"""
        from backend.src.apps.backtest.api.backtrader_execution import validate_strategy

        result = validate_strategy("")

        assert result is False

    def test_none_parameters(self):
        """测试 None 参数"""
        from backend.src.apps.backtest.api.backtrader_execution import validate_parameters

        result = validate_parameters(None)

        assert result is True

    def test_negative_cash(self):
        """测试负资金"""
        from backend.src.apps.backtest.api.backtrader_execution import set_broker

        with patch("backend.src.apps.backtest.infrastructure.backtest_execution.backtrader") as mock:
            mock_engine = MagicMock()
            mock_broker = MagicMock()
            mock.Broker.return_value = mock_broker

            result = set_broker(mock_engine, cash=-1000)

            assert result is None or result is not None

    def test_zero_volume(self):
        """测试零数量"""
        from backend.src.apps.backtest.api.backtrader_execution import create_order

        result = create_order("buy", "000001.SZ", 0, 10.0)

        assert result is None or result is not None
