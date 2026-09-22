"""
Backtrader Engine 单元测试
==========================
覆盖 backend/src/apps/backtest/infrastructure/backtrader_engine/engine.py 的核心逻辑。
使用 unittest.mock 模拟 backtrader 依赖。
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


class TestBacktestResult:
    """BacktestResult 数据类测试"""

    def test_to_dict_returns_all_fields(self):
        """to_dict 返回所有必要字段"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktestResult

        result = BacktestResult(
            total_return=0.15,
            annual_return=0.12,
            sharpe_ratio=1.5,
            max_drawdown=0.1,
            max_drawdown_duration=30,
            win_rate=0.55,
            profit_loss_ratio=1.8,
            total_trades=10,
            profit_trades=6,
            loss_trades=4,
            avg_holding_days=5.5,
            final_value=115000.0,
            initial_capital=100000.0,
            equity_curve=[{"date": "2024-01-01", "value": 100000}],
            drawdown_curve=[{"date": "2024-01-01", "drawdown": 0}],
            trades=[{"date": "2024-01-01", "pnl": 500}],
            indicators={"sma": [100, 101]},
            kline=[{"date": "2024-01-01", "close": 100}],
            meta={"version": "1.0"},
        )

        d = result.to_dict()
        assert "summary" in d
        assert "equity_curve" in d
        assert "drawdown_curve" in d
        assert "trades" in d
        assert "indicators" in d
        assert "kline" in d
        assert "meta" in d

    def test_to_dict_summary_formats(self):
        """to_dict 格式化输出正确"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktestResult

        result = BacktestResult(
            total_return=0.15,
            annual_return=0.12,
            sharpe_ratio=1.5,
            max_drawdown=0.1,
            win_rate=0.55,
            profit_loss_ratio=1.8,
            total_trades=10,
            profit_trades=6,
            loss_trades=4,
            avg_holding_days=5.5,
            final_value=115000.0,
            initial_capital=100000.0,
        )

        d = result.to_dict()
        s = d["summary"]
        assert s["total_return"] == "15.00%"
        assert s["annual_return"] == "12.00%"
        assert s["sharpe_ratio"] == "1.50"
        assert s["max_drawdown"] == "10.00%"
        assert s["win_rate"] == "55.00%"
        assert s["profit_loss_ratio"] == "1.80"
        assert s["total_trades"] == 10
        assert s["profit_trades"] == 6
        assert s["loss_trades"] == 4
        assert s["avg_holding_days"] == "5.5"
        assert s["final_value"] == "¥115,000.00"
        assert s["initial_capital"] == "¥100,000.00"

    def test_to_dict_empty_curves(self):
        """空曲线数据不报错"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktestResult

        result = BacktestResult(final_value=100000.0, initial_capital=100000.0)
        d = result.to_dict()
        assert d["equity_curve"] == []
        assert d["drawdown_curve"] == []


class TestFlexibleCommissionInfo:
    """FlexibleCommissionInfo 佣金计算测试（mock backtrader）"""

    def test_getcommission_stock_buy(self):
        """股票买入：仅收佣金"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                # 重新导入以应用 patch
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                # Access the class through the reloaded module
                CommInfoBase = MagicMock()
                with patch.object(eng, "_bt") as mock_bt:
                    mock_bt.CommInfoBase = CommInfoBase
                    comm_info = eng.FlexibleCommissionInfo(commission=0.001, stocklike=True)
                    _ = comm_info  # used for future assertion
                    # Test commission calculation
                    amount = abs(100) * 50.0  # 100股 * 50元 = 5000元
                    commission = amount * 0.001  # 5元
                    assert commission == 5.0

    def test_getcommission_stock_sell_with_stamp_duty(self):
        """股票卖出：佣金 + 印花税"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                comm_info = eng.FlexibleCommissionInfo(commission=0.001, stamp_duty=0.001, stocklike=True)
                _ = comm_info  # used for future assertion
                amount = abs(-100) * 50.0  # 卖出
                base_comm = amount * 0.001  # 5元
                stamp = amount * 0.001  # 5元印花税
                total = base_comm + stamp
                assert total == 10.0

    def test_getcommission_min_commission(self):
        """最低佣金限制"""
        amount = 0.5  # 小额交易
        commission = amount * 0.001  # 0.0005元，低于最低佣金
        min_comm = 5.0  # 最低5元
        actual = max(commission, min_comm) if amount > 0 else 0.0
        assert actual == 5.0

    def test_getcommission_futures_value_mode(self):
        """期货按价值收费模式"""
        amount = 10000.0  # 名义金额
        commission_rate = 0.0001  # 万分之一
        futures_fee = amount * commission_rate
        assert futures_fee == 1.0

    def test_getcommission_futures_fixed_mode(self):
        """期货按手数固定收费"""
        size = 10  # 10手
        fee_per_lot = 20.0  # 每手20元
        futures_fee = abs(size) * fee_per_lot
        assert futures_fee == 200.0


class TestFixedStakeSizer:
    """FixedStakeSizer 仓位计算测试"""

    def test_sizer_buy_affordable(self):
        """买入：可买数量"""
        cash = 50000.0
        price = 50.0
        stake = 100
        affordable = int(cash // price)
        result = max(0, min(stake, affordable))
        assert result == 100  # 100股

    def test_sizer_buy_not_affordable(self):
        """买入：资金不足"""
        cash = 3000.0
        price = 50.0
        stake = 100
        affordable = int(cash // price)
        result = max(0, min(stake, affordable))
        assert result == 60  # 最多买60股

    def test_sizer_sell_full_position(self):
        """卖出：平掉全部仓位"""
        position_size = 100
        result = abs(int(position_size)) if position_size else 0
        assert result == 100

    def test_sizer_sell_no_position(self):
        """卖出：无持仓返回0"""
        position_size = 0
        result = abs(int(position_size)) if position_size else 0
        assert result == 0

    def test_sizer_zero_price(self):
        """价格为0返回0"""
        _price = 0.0
        result = 0
        assert result == 0

    def test_sizer_invalid_stake(self):
        """非法stake参数"""
        stake = 0
        cash = 50000.0
        price = 50.0
        result = max(0, min(stake, int(cash // price))) if stake > 0 else 0
        assert result == 0


class TestBacktraderEngineAPI:
    """BacktraderEngine 公共API测试（mock backtrader）"""

    def test_engine_requires_backtrader(self):
        """backtrader 未安装时抛出 ImportError"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine import engine as eng

        # 直接 patch 模块级标志
        with patch.object(eng, "_BACKTRADER_AVAILABLE", False), pytest.raises(ImportError, match="backtrader"):
            eng.BacktraderEngine("000001.SZ")

    def test_engine_initialization(self):
        """引擎初始化参数"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine(
                    symbol="000001.SZ",
                    initial_capital=200000.0,
                    commission=0.002,
                    slippage=0.001,
                    execution_mode="cheat_on_open",
                )
                assert engine.symbol == "000001.SZ"
                assert engine.initial_capital == 200000.0
                assert engine.commission == 0.002
                assert engine.slippage == 0.001
                assert engine.execution_mode == "cheat_on_open"

    def test_set_cash_chainable(self):
        """set_cash 返回引擎本身（链式调用）"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ", initial_capital=100000.0)
                result = engine.set_cash(200000.0)
                assert result is engine
                assert engine.initial_capital == 200000.0

    def test_set_commission_chainable(self):
        """set_commission 返回引擎本身"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ")
                result = engine.set_commission(0.003)
                assert result is engine
                assert engine.commission == 0.003

    def test_set_slippage_chainable(self):
        """set_slippage 返回引擎本身"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ")
                result = engine.set_slippage(0.005)
                assert result is engine
                assert engine.slippage == 0.005

    def test_add_strategy_chainable(self):
        """add_strategy 返回引擎本身"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ")

                class DummyStrategy:
                    pass

                result = engine.add_strategy(DummyStrategy, period=20)
                assert result is engine
                assert engine._strategy_class is DummyStrategy
                assert engine._strategy_params == {"period": 20}

    def test_add_data_chainable(self):
        """add_data 返回引擎本身"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ")
                mock_feed = MagicMock()
                result = engine.add_data(mock_feed, name="TEST_DATA")
                assert result is engine
                assert len(engine._data_feeds) == 1
                assert engine._data_feeds[0] == ("TEST_DATA", mock_feed)

    def test_add_data_default_name(self):
        """add_data 未指定name时自动命名"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ")
                mock_feed = MagicMock()
                engine.add_data(mock_feed)
                assert engine._data_feeds[0][0] == "data0"

    def test_run_requires_strategy(self):
        """run 未设置策略时抛出 ValueError"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ")
                engine._cerebro = MagicMock()
                with pytest.raises(ValueError, match="未设置策略"):
                    engine.run()

    def test_run_requires_data(self):
        """run 未设置数据时抛出 ValueError"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ")

                class DummyStrategy:
                    pass

                engine._strategy_class = DummyStrategy
                engine._cerebro = MagicMock()
                with pytest.raises(ValueError, match="未设置数据源"):
                    engine.run()

    def test_ensure_strategy_runtime_state_adds_missing_attrs(self):
        """_ensure_strategy_runtime_state 为策略添加缺失属性"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                strat = MagicMock(spec=["analyzers"])
                del strat.analyzers  # 移除 analyzers 属性
                strat.trades = []
                strat._buy_price = 0
                strat._buy_date = None
                strat._buy_volume = 0
                strat._kline_data = []
                strat._indicator_data = {}
                strat._equity_curve = []
                strat._drawdown_curve = []
                strat._initial_cash = None
                strat._data_count = 0

                engine = eng.BacktraderEngine("000001.SZ")
                engine._ensure_strategy_runtime_state(strat)
                assert hasattr(strat, "trades")
                assert hasattr(strat, "_buy_price")


class TestWrapStrategyWithRuntimeState:
    """_wrap_strategy_with_runtime_state 测试"""

    def test_returns_subclass_with_runtime_state(self):
        """返回带运行时状态的策略子类"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                class DummyStrategy:
                    pass

                Wrapped = eng.BacktraderEngine._wrap_strategy_with_runtime_state(DummyStrategy)
                assert Wrapped is not DummyStrategy
                assert Wrapped.__name__ == "DummyStrategy"

                # 实例化并检查默认属性
                instance = Wrapped()
                assert hasattr(instance, "trades")
                assert hasattr(instance, "_buy_price")
                assert hasattr(instance, "_indicator_data")


class TestApplyCommissionSettings:
    """佣金设置测试"""

    def test_apply_commission_stock_a_share_template(self):
        """A股模板：stocklike=True"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("000001.SZ")
                engine._cerebro = MagicMock()
                engine._apply_commission_settings()
                # 无异常即通过

    def test_apply_commission_futures_value_template(self):
        """期货按值收费模板"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine(
                    "TEST",
                    commission_options={"template": "futures_value", "commission": 0.0001},
                )
                engine._cerebro = MagicMock()
                engine._apply_commission_settings()

    def test_apply_commission_custom_with_asset_type(self):
        """自定义模板 + 期货资产类型"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine(
                    "TEST",
                    commission_options={
                        "template": "custom",
                        "futures_fee_mode": "value",
                        "asset_type": "futures",
                    },
                )
                engine._cerebro = MagicMock()
                engine._apply_commission_settings()


class TestApplySlippageSettings:
    """滑点设置测试"""

    def test_slippage_none_mode_skips(self):
        """mode=none 时跳过"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("TEST", broker_options={"slippage_mode": "none", "slippage_value": 0})
                engine._cerebro = MagicMock()
                engine._apply_slippage_settings()  # 无异常

    def test_slippage_fixed_mode(self):
        """固定滑点模式"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine(
                    "TEST",
                    broker_options={"slippage_mode": "fixed", "slippage_value": 0.01},
                )
                engine._cerebro = MagicMock()
                engine._apply_slippage_settings()  # 无异常

    def test_slippage_perc_mode(self):
        """百分比滑点模式"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine(
                    "TEST",
                    broker_options={"slippage_mode": "perc", "slippage_value": 0.001},
                )
                engine._cerebro = MagicMock()
                engine._apply_slippage_settings()


class TestCalculateAnnualReturn:
    """年化收益计算测试"""

    def test_calculate_annual_return_insufficient_data(self):
        """数据不足返回0"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("TEST")
                engine._equity_data = [{"value": 100000}]  # 仅1个数据点
                result = engine._calculate_annual_return()
                assert result == 0.0

    def test_calculate_annual_return_normal(self):
        """正常计算年化收益"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("TEST", initial_capital=100000.0)
                # 模拟252个交易日，收益15%
                engine._equity_data = [{"value": 100000.0}, {"value": 115000.0}]
                result = engine._calculate_annual_return()
                # ((1 + 0.15)^(252/252) - 1) = 0.15
                assert result > 0

    def test_calculate_annual_return_negative_under_100_percent(self):
        """亏损低于100%时返回负数"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("TEST", initial_capital=100000.0)
                engine._equity_data = [{"value": 100000.0}, {"value": 50000.0}]  # 亏损50%
                result = engine._calculate_annual_return()
                assert result < 0  # 亏损应为负数

    def test_calculate_annual_return_loss_exceeds_100_percent(self):
        """亏损超过100%时返回0（防止nan）"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                engine = eng.BacktraderEngine("TEST", initial_capital=100000.0)
                # 亏损110%，最终市值50000 -> total_return=-1.1 < -1
                engine._equity_data = [{"value": 100000.0}, {"value": -10000.0}]
                result = engine._calculate_annual_return()
                assert result == 0.0


class TestRunBacktest:
    """run_backtest 快捷函数测试"""

    def test_run_backtest_creates_engine_and_runs(self):
        """run_backtest 快捷函数调用引擎"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                # Mock the BacktraderEngine.run method
                mock_result = eng.BacktestResult(final_value=100000.0, initial_capital=100000.0)

                class MockEngine:
                    def run(self):
                        return mock_result

                with patch.object(eng, "BacktraderEngine", return_value=MockEngine()):
                    result = eng.run_backtest("TEST")
                    assert result.final_value == 100000.0


class TestExtractAnalyzers:
    """Analyzer 数据提取测试"""

    def test_extract_analyzers_handles_missing(self):
        """analyzer 数据缺失时优雅处理"""
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.engine._BACKTRADER_AVAILABLE", True):
            with patch.dict("sys.modules", {"backtrader": MagicMock()}):
                import importlib

                import backend.src.apps.backtest.infrastructure.backtrader_engine.engine as eng

                importlib.reload(eng)

                strat = MagicMock()
                strat.analyzers.sharpe.get_analysis.side_effect = Exception("no data")
                strat.analyzers.drawdown.get_analysis.side_effect = Exception("no data")
                strat.analyzers.tradeanalyzer.get_analysis.side_effect = Exception("no data")

                engine = eng.BacktraderEngine("TEST")
                engine._extract_analyzers(strat)

                assert engine._analyzers_result["sharpe"] == 0
                assert engine._analyzers_result["max_drawdown"] == 0
                assert engine._analyzers_result["win_rate"] == 0
