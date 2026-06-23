"""测试 BacktraderAdapter 引擎适配器

覆盖 infrastructure/engine_adapter.py 的所有方法。
使用 Mock 隔离 backtrader 依赖。
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

import pytest

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestBacktraderAdapter(unittest.TestCase):
    """测试 BacktraderAdapter 类"""

    def setUp(self):
        """设置测试方法"""
        # 创建 mock backtrader 模块
        self.mock_bt = MagicMock()
        self.mock_cerebro = MagicMock()
        self.mock_bt.Cerebro.return_value = self.mock_cerebro

        # 设置 broker 相关 mock
        self.mock_cerebro.broker = MagicMock()
        self.mock_cerebro.broker.getvalue.return_value = 1100000.0

        # 设置 analyzers mock（模拟真实 analyzer 行为）
        self.mock_strat = MagicMock()
        # 让 run() 直接返回，避免执行真实 backtrader 逻辑
        self.mock_cerebro.run.return_value = [self.mock_strat]

        # Mock analyzers.get_analysis() 返回结构化数据
        self.mock_sharpe = MagicMock()
        self.mock_sharpe.get_analysis.return_value = {"sharperatio": 1.5}
        self.mock_drawdown = MagicMock()
        self.mock_drawdown.get_analysis.return_value = {"max": {"moneydown": 50000}}
        self.mock_returns = MagicMock()
        self.mock_returns.get_analysis.return_value = {"rtot": 0.15}
        self.mock_trades = MagicMock()
        self.mock_trades.get_analysis.return_value = {
            "total": {"closed": 10},
            "won": {"total": 6},
        }

        # 设置 analyzers 属性（getattr 返回 MagicMock，自动具有 .get() 方法）
        self.mock_strat.analyzers = MagicMock()
        self.mock_strat.analyzers.get.side_effect = lambda k: {
            "sharpe": self.mock_sharpe,
            "drawdown": self.mock_drawdown,
            "returns": self.mock_returns,
            "trades": self.mock_trades,
        }.get(k, MagicMock())

        # Patch backtrader 模块: 同时 patch sys.modules 和 engine_adapter 命名空间中的 _bt
        self.patcher_modules = patch.dict("sys.modules", {"backtrader": self.mock_bt})
        self.patcher_modules.start()

        # 导入后 patch engine_adapter 命名空间中的 _bt，这样即使模块已缓存真实 backtrader 也能覆盖
        from backend.src.apps.backtest.infrastructure import engine_adapter

        self.patcher_ns = patch.object(engine_adapter, "_bt", self.mock_bt)
        self.patcher_ns.start()
        # 同步 patch _BACKTRADER_AVAILABLE 标志
        self.patcher_available = patch.object(engine_adapter, "_BACKTRADER_AVAILABLE", True)
        self.patcher_available.start()

        # 现在可以安全导入
        from backend.src.apps.backtest.infrastructure.engine_adapter import BacktraderAdapter

        self.BacktraderAdapter = BacktraderAdapter

    def tearDown(self):
        """清理测试方法"""
        self.patcher_available.stop()
        self.patcher_ns.stop()
        self.patcher_modules.stop()

    def test_init_success(self):
        """测试成功初始化"""
        adapter = self.BacktraderAdapter(
            initial_capital=1000000.0,
            commission=0.0003,
            slippage=0.0,
        )
        assert adapter.initial_capital == 1000000.0
        assert adapter.commission == 0.0003
        assert adapter.slippage == 0.0
        assert adapter._cerebro is None
        assert len(adapter._data_feeds) == 0
        assert adapter._strategy_class is None

    def test_init_default_values(self):
        """测试默认参数"""
        adapter = self.BacktraderAdapter()
        assert adapter.initial_capital == 1000000.0
        assert adapter.commission == 0.0003
        assert adapter.slippage == 0.0

    def test_set_config_all_params(self):
        """测试设置所有配置"""
        adapter = self.BacktraderAdapter()
        result = adapter.set_config(
            initial_capital=2000000.0,
            commission=0.001,
            slippage=0.0001,
        )
        assert adapter.initial_capital == 2000000.0
        assert adapter.commission == 0.001
        assert adapter.slippage == 0.0001
        assert result is adapter  # 返回self支持链式调用

    def test_set_config_partial(self):
        """测试部分设置配置"""
        adapter = self.BacktraderAdapter(
            initial_capital=1000000.0,
            commission=0.0003,
            slippage=0.0,
        )
        adapter.set_config(commission=0.0005)
        assert adapter.initial_capital == 1000000.0  # 未改变
        assert adapter.commission == 0.0005
        assert adapter.slippage == 0.0  # 未改变

    def test_set_config_none_values(self):
        """测试传入None值不改变配置"""
        adapter = self.BacktraderAdapter(
            initial_capital=1000000.0,
            commission=0.0003,
        )
        adapter.set_config(initial_capital=None, commission=None)
        assert adapter.initial_capital == 1000000.0
        assert adapter.commission == 0.0003

    def test_add_data_with_name(self):
        """测试添加数据（指定名称）"""
        adapter = self.BacktraderAdapter()
        mock_feed = MagicMock()
        result = adapter.add_data(mock_feed, name="沪深300")
        assert len(adapter._data_feeds) == 1
        assert adapter._data_feeds[0] == ("沪深300", mock_feed)
        assert result is adapter

    def test_add_data_without_name(self):
        """测试添加数据（自动生成名称）"""
        adapter = self.BacktraderAdapter()
        mock_feed1 = MagicMock()
        mock_feed2 = MagicMock()

        adapter.add_data(mock_feed1)
        adapter.add_data(mock_feed2)

        assert len(adapter._data_feeds) == 2
        assert adapter._data_feeds[0][0] == "data0"
        assert adapter._data_feeds[1][0] == "data1"

    def test_add_strategy_success(self):
        """测试添加策略"""
        adapter = self.BacktraderAdapter()
        mock_strategy_class = MagicMock()
        mock_strategy_class.__name__ = "MockStrategy"

        result = adapter.add_strategy(mock_strategy_class, param1="value1", param2=100)

        assert adapter._strategy_class is mock_strategy_class
        assert adapter._strategy_params == {"param1": "value1", "param2": 100}
        assert result is adapter

    def test_run_success(self):
        """测试成功执行回测"""
        adapter = self.BacktraderAdapter()

        # 添加数据源和策略
        mock_feed = MagicMock()
        mock_strategy = MagicMock()
        mock_strategy.__name__ = "MockStrategy"

        adapter.add_data(mock_feed, "测试数据")
        adapter.add_strategy(mock_strategy, fast_period=10, slow_period=20)

        # 执行回测
        result = adapter.run()

        # 验证 Cerebro 配置
        self.mock_bt.Cerebro.assert_called_once()
        self.mock_cerebro.broker.setcash.assert_called_once_with(1000000.0)
        self.mock_cerebro.broker.setcommission.assert_called_once_with(commission=0.0003)

        # 验证数据添加
        self.mock_cerebro.adddata.assert_called_once_with(mock_feed, name="测试数据")

        # 验证策略添加
        self.mock_cerebro.addstrategy.assert_called_once_with(mock_strategy, fast_period=10, slow_period=20)

        # 验证分析器添加
        self.mock_cerebro.addanalyzer.assert_any_call(self.mock_bt.analyzers.SharpeRatio, _name="sharpe")
        self.mock_cerebro.addanalyzer.assert_any_call(self.mock_bt.analyzers.DrawDown, _name="drawdown")
        self.mock_cerebro.addanalyzer.assert_any_call(self.mock_bt.analyzers.Returns, _name="returns")
        self.mock_cerebro.addanalyzer.assert_any_call(self.mock_bt.analyzers.TradeAnalyzer, _name="trades")

        # 验证运行
        self.mock_cerebro.run.assert_called_once()

        # 验证返回结果
        assert "summary" in result
        assert result["final_value"] == 1100000.0

    def test_run_with_date_filter(self):
        """测试带日期过滤的回测"""
        adapter = self.BacktraderAdapter()

        mock_feed = MagicMock()
        mock_strategy = MagicMock()
        mock_strategy.__name__ = "MockStrategy"

        adapter.add_data(mock_feed)
        adapter.add_strategy(mock_strategy)

        # 执行回测（带日期参数）
        result = adapter.run(start_date="2024-01-01", end_date="2024-12-31")

        # 验证运行成功
        assert result["final_value"] == 1100000.0

    def test_run_no_strategy_raises(self):
        """测试未设置策略时抛出异常"""
        adapter = self.BacktraderAdapter()

        mock_feed = MagicMock()
        adapter.add_data(mock_feed)

        with pytest.raises(ValueError, match="未设置策略"):
            adapter.run()

    def test_run_no_data_raises(self):
        """测试未设置数据时抛出异常"""
        adapter = self.BacktraderAdapter()

        mock_strategy = MagicMock()
        mock_strategy.__name__ = "MockStrategy"
        adapter.add_strategy(mock_strategy)

        with pytest.raises(ValueError, match="未设置数据源"):
            adapter.run()

    def test_run_import_error(self):
        """测试 backtrader 未安装时抛出异常"""
        # 这个测试需要模拟 _BACKTRADER_AVAILABLE = False
        # 由于模块级变量难以模拟，我们测试 __init__ 中的检查
        with (
            patch("backend.src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE", False),
            pytest.raises(ImportError, match="backtrader 未安装"),
        ):
            self.BacktraderAdapter()


class TestBacktestEngineFactory(unittest.TestCase):
    """测试 BacktestEngineFactory 工厂类"""

    def test_create_backtrader_engine(self):
        """测试创建 Backtrader 引擎"""
        from backend.src.apps.backtest.infrastructure.engine_adapter import BacktestEngineFactory, BacktraderAdapter

        with patch("backend.src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE", True):
            engine = BacktestEngineFactory.create_backtrader_engine(
                initial_capital=500000.0,
                commission=0.0005,
            )
            assert isinstance(engine, BacktraderAdapter)
            assert engine.initial_capital == 500000.0
            assert engine.commission == 0.0005


if __name__ == "__main__":
    unittest.main()
