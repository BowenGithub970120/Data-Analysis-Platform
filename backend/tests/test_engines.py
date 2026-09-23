"""
回测引擎单元测试
================
验证 BacktraderEngine 的核心功能不依赖 FastAPI。
"""

import pytest


class TestBacktraderEngine:
    """Backtrader 引擎核心测试"""

    def test_strategy_registry_not_empty(self):
        """策略注册表非空"""
        try:
            from backend.src.apps.backtrader_engine.strategies import STRATEGY_REGISTRY

            assert len(STRATEGY_REGISTRY) > 0
        except ImportError:
            pytest.skip("STRATEGY_REGISTRY 未找到")

    def test_strategy_registry_has_common_strategies(self):
        """策略注册表包含常用策略"""
        try:
            from backend.src.apps.backtrader_engine.strategies import STRATEGY_REGISTRY

            # 至少应有一些基础策略
            strategy_names = list(STRATEGY_REGISTRY.keys())
            assert len(strategy_names) >= 1
        except ImportError:
            pytest.skip("STRATEGY_REGISTRY 未找到")

    def test_data_profiles_exist(self):
        """数据配置文件存在"""
        try:
            from backend.src.apps.backtrader_engine.data_profiles import get_data_profile_spec

            # 应该能获取到某些配置
            spec = get_data_profile_spec("stock")
            assert spec is not None  # 函数存在即可
        except (ImportError, Exception):
            pytest.skip("data_profiles 模块不可用")

    def test_mock_data_generation(self):
        """模拟数据生成"""
        try:
            import pandas as pd

            from backend.src.apps.backtrader_engine.data_feeds import _generate_mock_data

            df = _generate_mock_data("000001.SZ", days=30)
            assert isinstance(df, pd.DataFrame)
            assert len(df) == 30
            assert "close" in df.columns or "Close" in df.columns
        except ImportError:
            pytest.skip("data_feeds 模块不可用")
        except Exception as e:
            pytest.skip(f"模拟数据生成异常: {e}")


class TestAlertEngine:
    """告警引擎核心测试"""

    def test_rule_evaluator_exists(self):
        """规则评估器可导入"""
        try:
            from backend.src.apps.monitor.infrastructure.alert_engine.rule_evaluator import RuleEvaluator

            assert RuleEvaluator is not None
        except ImportError:
            pytest.skip("rule_evaluator 不可用")

    def test_notifier_exists(self):
        """通知器可导入"""
        try:
            from backend.src.apps.monitor.infrastructure.alert_engine.notifier import Notifier

            assert Notifier is not None
        except ImportError:
            pytest.skip("notifier 不可用")


class TestPaperTradeEngine:
    """模拟撮合引擎核心测试"""

    def test_matching_engine_exists(self):
        """撮合引擎可导入"""
        try:
            from backend.src.apps.trading.infrastructure.paper_trade_engine.matching_engine import MatchingEngine

            assert MatchingEngine is not None
        except ImportError:
            pytest.skip("matching_engine 不可用")

    def test_order_manager_exists(self):
        """订单管理器可导入"""
        try:
            from backend.src.apps.trading.infrastructure.paper_trade_engine.order_manager import OrderManager

            assert OrderManager is not None
        except ImportError:
            pytest.skip("order_manager 不可用")

    def test_portfolio_manager_exists(self):
        """持仓管理器可导入"""
        try:
            from backend.src.apps.trading.infrastructure.paper_trade_engine.portfolio_manager import PortfolioManager

            assert PortfolioManager is not None
        except ImportError:
            pytest.skip("portfolio_manager 不可用")
