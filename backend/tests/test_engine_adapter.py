"""测试 Backtrader 引擎适配器

覆盖 src/apps/backtest/infrastructure/engine_adapter.py 的所有类和方法。
使用 Mock 隔离 backtrader 依赖。
"""

import os
import sys
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


class TestBacktraderAdapterBasic:
    """测试 BacktraderAdapter 基本功能"""

    def test_adapter_init_default(self):
        """测试默认初始化"""
        with (
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE",
                True,
            ),
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._bt",
                MagicMock(),
            ),
        ):
            # 需要重新导入以获取 mock 后的值
            import importlib

            import backend.src.apps.backtest.infrastructure.engine_adapter as module

            importlib.reload(module)

            # 由于在模块级别 mock，需要确保 _BACKTRADER_AVAILABLE 为 True
            module._BACKTRADER_AVAILABLE = True
            mock_bt = MagicMock()
            module._bt = mock_bt

            from backend.src.apps.backtest.infrastructure.engine_adapter import (
                BacktraderAdapter,
            )

            adapter = BacktraderAdapter()
            assert adapter.initial_capital == 1000000.0
            assert adapter.commission == 0.0003
            assert adapter.slippage == 0.0

    def test_adapter_init_custom(self):
        """测试自定义值初始化"""
        with (
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE",
                True,
            ),
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._bt",
                MagicMock(),
            ),
        ):
            import importlib

            import backend.src.apps.backtest.infrastructure.engine_adapter as module

            importlib.reload(module)

            module._BACKTRADER_AVAILABLE = True
            module._bt = MagicMock()

            from backend.src.apps.backtest.infrastructure.engine_adapter import (
                BacktraderAdapter,
            )

            adapter = BacktraderAdapter(
                initial_capital=500000.0,
                commission=0.0002,
                slippage=0.001,
            )
            assert adapter.initial_capital == 500000.0
            assert adapter.commission == 0.0002
            assert adapter.slippage == 0.001

    def test_adapter_not_available_raises(self):
        """测试 backtrader 不可用时抛出异常"""
        with patch(
            "backend.src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE",
            False,
        ):
            from backend.src.apps.backtest.infrastructure.engine_adapter import (
                BacktraderAdapter,
            )

            with pytest.raises(ImportError, match="backtrader 未安装"):
                BacktraderAdapter()


class TestBacktraderAdapterMethods:
    """测试 BacktraderAdapter 方法"""

    @pytest.fixture
    def mock_bt(self):
        """创建 mock backtrader 模块"""
        mock = MagicMock()
        mock.Cerebro = MagicMock()

        # Mock Cerebro 实例
        mock_cerebro = MagicMock()
        mock.broker = MagicMock()
        mock_cerebro.broker = mock.broker
        mock.Cerebro.return_value = mock_cerebro

        # Mock 分析器
        mock.analyzers.SharpeRatio = MagicMock()
        mock.analyzers.DrawDown = MagicMock()
        mock.analyzers.Returns = MagicMock()
        mock.analyzers.TradeAnalyzer = MagicMock()

        return mock

    @pytest.fixture
    def adapter(self, mock_bt):
        """创建已配置的 adapter"""
        with (
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE",
                True,
            ),
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._bt",
                mock_bt,
            ),
        ):
            import importlib

            import backend.src.apps.backtest.infrastructure.engine_adapter as module

            importlib.reload(module)

            module._BACKTRADER_AVAILABLE = True
            module._bt = mock_bt

            from backend.src.apps.backtest.infrastructure.engine_adapter import (
                BacktraderAdapter,
            )

            return BacktraderAdapter(initial_capital=1000000.0, commission=0.0003)

    def test_set_config(self, adapter):
        """测试 set_config 方法"""
        result = adapter.set_config(
            initial_capital=2000000.0,
            commission=0.0002,
            slippage=0.001,
        )
        assert adapter.initial_capital == 2000000.0
        assert adapter.commission == 0.0002
        assert adapter.slippage == 0.001
        assert result is adapter  # 返回 self

    def test_set_config_partial(self, adapter):
        """测试 set_config 部分更新"""
        adapter.set_config(initial_capital=2000000.0)
        assert adapter.initial_capital == 2000000.0
        assert adapter.commission == 0.0003  # 保持不变

    def test_add_data(self, adapter):
        """测试 add_data 方法"""
        mock_feed = MagicMock()
        result = adapter.add_data(mock_feed, name="TEST")
        assert len(adapter._data_feeds) == 1
        assert adapter._data_feeds[0] == ("TEST", mock_feed)
        assert result is adapter  # 返回 self

    def test_add_data_auto_name(self, adapter):
        """测试 add_data 自动命名"""
        mock_feed = MagicMock()
        adapter.add_data(mock_feed)
        adapter.add_data(mock_feed)
        assert adapter._data_feeds[0][0] == "data0"
        assert adapter._data_feeds[1][0] == "data1"

    def test_add_strategy(self, adapter):
        """测试 add_strategy 方法"""
        mock_strategy = MagicMock()
        result = adapter.add_strategy(mock_strategy, param1=100, param2="test")
        assert adapter._strategy_class == mock_strategy
        assert adapter._strategy_params == {"param1": 100, "param2": "test"}
        assert result is adapter  # 返回 self

    def test_run_without_strategy_raises(self, adapter):
        """测试 run() 未设置策略时抛出 ValueError"""
        with pytest.raises(ValueError, match="未设置策略"):
            adapter.run()

    def test_run_without_data_raises(self, adapter):
        """测试 run() 未设置数据源时抛出 ValueError"""
        mock_strategy = MagicMock()
        adapter.add_strategy(mock_strategy)

        with pytest.raises(ValueError, match="未设置数据源"):
            adapter.run()

    def test_extract_results_empty(self, adapter):
        """测试 _extract_results 空结果"""
        result = adapter._extract_results([], 1000000.0)
        assert result["final_value"] == 1000000.0
        assert result["summary"]["total_return"] == 0.0

    def test_extract_results_with_profit(self, adapter):
        """测试 _extract_results 有盈利"""
        result = adapter._extract_results([], 1100000.0)
        assert result["final_value"] == 1100000.0
        assert result["summary"]["total_return"] == 0.1  # 10% 收益

    def test_extract_results_loss(self, adapter):
        """测试 _extract_results 有亏损"""
        result = adapter._extract_results([], 900000.0)
        assert result["final_value"] == 900000.0
        assert result["summary"]["total_return"] == -0.1  # -10% 亏损


class TestBacktestEngineFactory:
    """测试 BacktestEngineFactory 工厂类"""

    def test_create_backtrader_engine(self):
        """测试创建 Backtrader 引擎"""
        with (
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE",
                True,
            ),
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._bt",
                MagicMock(),
            ),
        ):
            import importlib

            import backend.src.apps.backtest.infrastructure.engine_adapter as module

            importlib.reload(module)

            module._BACKTRADER_AVAILABLE = True
            module._bt = MagicMock()

            from backend.src.apps.backtest.infrastructure.engine_adapter import (
                BacktestEngineFactory,
                BacktraderAdapter,
            )

            factory = BacktestEngineFactory()
            engine = factory.create_backtrader_engine(
                initial_capital=1000000.0,
                commission=0.0003,
            )
            assert isinstance(engine, BacktraderAdapter)
            assert engine.initial_capital == 1000000.0

    def test_factory_static_method(self):
        """测试工厂静态方法"""
        with (
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._BACKTRADER_AVAILABLE",
                True,
            ),
            patch(
                "backend.src.apps.backtest.infrastructure.engine_adapter._bt",
                MagicMock(),
            ),
        ):
            import importlib

            import backend.src.apps.backtest.infrastructure.engine_adapter as module

            importlib.reload(module)

            module._BACKTRADER_AVAILABLE = True
            module._bt = MagicMock()

            from backend.src.apps.backtest.infrastructure.engine_adapter import (
                BacktestEngineFactory,
            )

            engine = BacktestEngineFactory.create_backtrader_engine(
                initial_capital=500000.0,
            )
            assert engine.initial_capital == 500000.0
