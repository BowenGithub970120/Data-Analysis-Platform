"""测试策略注册表 - StrategyRegistry

覆盖 src/apps/backtest/infrastructure/strategy_registry.py。
"""

import os
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.src.apps.backtest.infrastructure.strategy_registry import (
    StrategyRegistry,
    get_strategy_registry,
)


class TestStrategyRegistry:
    """测试 StrategyRegistry"""

    @pytest.fixture
    def registry(self):
        return StrategyRegistry(scan_paths=[])

    @pytest.fixture
    def mock_strategy_class(self):
        """创建一个模拟的策略类"""
        cls = type("MockStrategy", (), {"name": "MockStrategy", "__doc__": "Mock strategy class"})
        return cls

    # ── 初始化 ─────────────────────────────────────────────────────

    def test_init_default_scan_paths(self):
        """测试默认扫描路径"""
        registry = StrategyRegistry()
        assert registry._scan_paths == ["backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library"]

    def test_init_custom_scan_paths(self):
        """测试自定义扫描路径"""
        registry = StrategyRegistry(scan_paths=["custom.path"])
        assert registry._scan_paths == ["custom.path"]

    def test_init_empty_strategies(self, registry):
        """测试初始化后策略字典为空"""
        assert registry._strategies == {}

    # ── register ──────────────────────────────────────────────────

    def test_register_strategy(self, registry, mock_strategy_class):
        """测试手动注册策略"""
        registry.register("TestStrategy", mock_strategy_class)
        assert "TestStrategy" in registry._strategies
        assert registry._strategies["TestStrategy"] == mock_strategy_class

    def test_register_multiple_strategies(self, registry, mock_strategy_class):
        """测试注册多个策略"""
        cls1 = type("StrategyA", (), {})
        cls2 = type("StrategyB", (), {})
        cls3 = type("StrategyC", (), {})
        registry.register("A", cls1)
        registry.register("B", cls2)
        registry.register("C", cls3)
        assert len(registry._strategies) == 3

    def test_register_overwrites_existing(self, registry, mock_strategy_class):
        """测试注册覆盖已存在的策略"""
        cls1 = type("StrategyV1", (), {"version": 1})
        cls2 = type("StrategyV2", (), {"version": 2})
        registry.register("TestStrategy", cls1)
        registry.register("TestStrategy", cls2)
        assert registry._strategies["TestStrategy"] == cls2

    # ── get_strategy_class ─────────────────────────────────────────

    def test_get_strategy_class_exists(self, registry, mock_strategy_class):
        """测试获取已注册的策略类"""
        registry.register("MyStrategy", mock_strategy_class)
        result = registry.get_strategy_class("MyStrategy")
        assert result == mock_strategy_class

    def test_get_strategy_class_not_exists(self, registry):
        """测试获取未注册的策略类返回 None"""
        result = registry.get_strategy_class("NonExistent")
        assert result is None

    def test_get_strategy_class_empty_registry(self, registry):
        """测试空注册表获取"""
        result = registry.get_strategy_class("Anything")
        assert result is None

    # ── list_strategies ────────────────────────────────────────────

    def test_list_strategies_empty(self, registry):
        """测试列出策略（空）"""
        assert registry.list_strategies() == []

    def test_list_strategies_single(self, registry, mock_strategy_class):
        """测试列出策略（单个）"""
        registry.register("OnlyStrategy", mock_strategy_class)
        assert registry.list_strategies() == ["OnlyStrategy"]

    def test_list_strategies_multiple(self, registry):
        """测试列出策略（多个）"""
        for name in ["Alpha", "Beta", "Gamma"]:
            registry.register(name, type(name, (), {}))
        result = registry.list_strategies()
        assert len(result) == 3
        assert set(result) == {"Alpha", "Beta", "Gamma"}

    def test_list_strategies_returns_list(self, registry):
        """测试 list_strategies 返回列表类型"""
        result = registry.list_strategies()
        assert isinstance(result, list)

    # ── auto_discover ──────────────────────────────────────────────

    def test_auto_discover_with_invalid_path(self):
        """测试自动发现处理无效路径"""
        registry = StrategyRegistry(scan_paths=["nonexistent.module.path"])
        # 应该捕获 ImportError 并继续，不抛异常
        registry.auto_discover()
        # 注册表应为空（路径无效，无策略被发现）
        assert registry._strategies == {}

    def test_auto_discover_with_empty_paths(self):
        """测试自动发现空路径列表"""
        registry = StrategyRegistry(scan_paths=[])
        registry.auto_discover()
        assert registry._strategies == {}

    def test_auto_discover_does_not_crash_on_exception(self):
        """测试自动发现不会因异常崩溃"""
        with patch("importlib.import_module", side_effect=ImportError("Mock error")):
            registry = StrategyRegistry(scan_paths=["some.module"])
            registry.auto_discover()  # 应该静默处理
            # 即使导入失败也不抛异常，注册表保持空
            assert registry._strategies == {}

    # ── _scan_strategy_dir ─────────────────────────────────────────

    def test_scan_strategy_dir_handles_invalid_module(self, registry, tmp_path):
        """测试扫描目录处理无效模块"""
        # 创建一个空的临时目录
        registry._scan_strategy_dir(tmp_path, "fake.base.path")
        # 应该静默处理，不抛异常，注册表保持空
        assert registry._strategies == {}

    # ── get_strategy_registry (单例) ─────────────────────────────

    def test_get_strategy_registry_returns_same_instance(self):
        """测试全局注册器返回同一实例"""
        # 重置全局实例
        import backend.src.apps.backtest.infrastructure.strategy_registry as sr_module

        sr_module._global_registry = None

        reg1 = get_strategy_registry()
        reg2 = get_strategy_registry()
        assert reg1 is reg2

    def test_get_strategy_registry_first_call_initializes(self):
        """测试首次调用初始化"""
        import backend.src.apps.backtest.infrastructure.strategy_registry as sr_module

        sr_module._global_registry = None

        with patch.object(StrategyRegistry, "auto_discover") as mock_discover:
            get_strategy_registry()
            mock_discover.assert_called_once()


class TestStrategyRegistryEdgeCases:
    """测试策略注册表边界情况"""

    @pytest.fixture
    def registry(self):
        return StrategyRegistry(scan_paths=[])

    def test_register_with_empty_name(self, registry):
        """测试空名称注册"""
        cls = type("Strategy", (), {})
        registry.register("", cls)
        assert "" in registry._strategies

    def test_register_with_special_chars_in_name(self, registry):
        """测试特殊字符名称"""
        cls = type("Strategy", (), {})
        registry.register("strategy-v1.0", cls)
        assert "strategy-v1.0" in registry._strategies

    def test_case_sensitivity(self, registry):
        """测试名称大小写敏感"""
        cls1 = type("StrategyA", (), {})
        cls2 = type(" strategya", (), {})
        registry.register("StrategyA", cls1)
        registry.register("strategya", cls2)
        assert "StrategyA" in registry._strategies
        assert "strategya" in registry._strategies
        assert registry._strategies["StrategyA"] != registry._strategies["strategya"]

    def test_list_strategies_after_multiple_operations(self, registry):
        """测试多次操作后列表正确"""
        cls = type("S", (), {})
        registry.register("A", cls)
        registry.register("B", cls)
        registry.register("C", cls)
        registry.get_strategy_class("B")
        registry.get_strategy_class("NonExistent")
        registry.register("D", cls)
        result = registry.list_strategies()
        assert set(result) == {"A", "B", "C", "D"}
