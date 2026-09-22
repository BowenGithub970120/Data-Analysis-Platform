"""
回测对比 API 测试
==================
覆盖 Comparison Model / Router 层。

运行: python -m pytest backend/tests/test_comparison_layers.py -v
"""

from __future__ import annotations

from backend.src.db.models.comparison import Comparison as ComparisonModel
from backend.src.shared.schemas.backtest import (
    BacktestRequest,
    BacktestResponse,
    GridParams,
    StrategyParams,
)

# ── ORM Model 层测试 ──────────────────────────────────────────────────────────


class TestComparisonORM:
    """Comparison ORM Model 测试。"""

    def test_comparison_creation(self):
        """测试创建 Comparison ORM 实例"""
        cmp = ComparisonModel(
            id="cmp-test-001",
            user_id="user-123",
            name="测试对比",
            description="测试描述",
            comparison_type="metrics",
        )
        assert cmp.id == "cmp-test-001"
        assert cmp.user_id == "user-123"
        assert cmp.name == "测试对比"
        assert cmp.comparison_type == "metrics"
        assert not cmp.is_public  # None (unset) or False
        assert not cmp.is_favorite
        assert cmp.backtest_task_ids == []

    def test_comparison_backtest_task_ids(self):
        """测试 backtest_task_ids 的 JSON 序列化/反序列化"""
        cmp = ComparisonModel(
            id="cmp-test-002",
            user_id="user-123",
            name="测试",
        )
        cmp.backtest_task_ids = ["task-1", "task-2", "task-3"]
        assert cmp.backtest_task_ids == ["task-1", "task-2", "task-3"]

    def test_comparison_data_property(self):
        """测试 comparison_data 属性的四个维度"""
        import json

        cmp = ComparisonModel(
            id="cmp-test-003",
            user_id="user-123",
            name="测试",
        )
        cmp.metrics_comparison_json = json.dumps({"strategy_a": {"sharpe": 1.5}})
        cmp.equity_comparison_json = json.dumps({"strategy_a": [100, 102, 105]})

        cd = cmp.comparison_data
        assert cd["metrics_comparison"]["strategy_a"]["sharpe"] == 1.5
        assert cd["equity_comparison"]["strategy_a"] == [100, 102, 105]
        assert cd["trades_comparison"] == {}
        assert cd["drawdown_comparison"] == {}

    def test_comparison_to_dict(self):
        """测试 to_dict 驼峰转换"""
        cmp = ComparisonModel(
            id="cmp-test-004",
            user_id="user-123",
            name="测试对比",
            comparison_type="full",
        )
        cmp.backtest_task_ids = ["task-1"]
        d = cmp.to_dict()
        assert d["id"] == "cmp-test-004"
        assert d["name"] == "测试对比"
        assert d["userId"] == "user-123"
        assert d["comparisonType"] == "full"
        assert d["backtestTaskIds"] == ["task-1"]
        assert "comparisonData" in d
        assert "createdAt" in d
        assert "updatedAt" in d

    def test_comparison_default_values(self):
        """测试默认值"""
        cmp = ComparisonModel(
            id="cmp-test-005",
            user_id="user-123",
            name="测试",
        )
        assert cmp.description in (None, "")  # ORM default may not apply in-memory
        assert not cmp.is_public  # None (unset) or False
        assert not cmp.is_favorite
        assert cmp.backtest_task_ids == []
        cd = cmp.comparison_data
        assert cd["metrics_comparison"] == {}
        assert cd["equity_comparison"] == {}


# ── Pydantic Model 层测试 ──────────────────────────────────────────────────────


class TestBacktestRequestNewSchema:
    """新版 BacktestRequest + StrategyParams 测试（2026-06-06 重构后）"""

    def test_minimal_request(self):
        """最小请求 - 不带 strategy_params"""
        req = BacktestRequest(
            symbol="000001.SZ",
            strategy="MACross",
            start_date="2024-01-01",
            end_date="2024-12-31",
        )
        assert req.symbol == "000001.SZ"
        assert req.strategy == "MACross"
        assert req.strategy_params is None
        assert req.initial_capital == 100000

    def test_with_grid_params(self):
        """带 Grid 策略参数的请求"""
        req = BacktestRequest(
            symbol="000001.SZ",
            strategy="Grid",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy_params=StrategyParams(
                grid=GridParams(
                    grid_size=0.02,
                    grid_count=10,
                    upper_price=15.0,
                    lower_price=10.0,
                ),
            ),
        )
        assert req.strategy_params.grid.grid_size == 0.02
        assert req.strategy_params.grid.grid_count == 10
        assert req.strategy_params.grid.upper_price == 15.0

    def test_with_multiple_strategy_params(self):
        """同时包含多个策略的参数（MACross + Risk）"""
        from backend.src.shared.schemas.backtest import MACrossParams, RiskParams

        req = BacktestRequest(
            symbol="000001.SZ",
            strategy="MACross",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy_params=StrategyParams(
                macross=MACrossParams(fast_period=5, slow_period=20),
                risk=RiskParams(use_stop=True, atr_mult_stoploss=2.0),
            ),
        )
        assert req.strategy_params.macross.fast_period == 5
        assert req.strategy_params.risk.use_stop is True
        assert req.strategy_params.risk.atr_mult_stoploss == 2.0

    def test_params_dict_compat(self):
        """兼容模式：params dict 仍可用"""
        req = BacktestRequest(
            symbol="000001.SZ",
            strategy="Grid",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy_params=StrategyParams(
                params={"custom_key": {"value": 42}},
            ),
        )
        assert req.strategy_params.params is not None
        assert req.strategy_params.params["custom_key"]["value"] == 42

    def test_backtest_response(self):
        """BacktestResponse 基本测试"""
        resp = BacktestResponse(data={"total_return": 0.15})
        assert resp.data is not None
        assert resp.error is None

        resp_err = BacktestResponse(error="error msg")
        assert resp_err.error == "error msg"
        assert resp_err.data is None


# ── _extract_sub_params 辅助函数测试 ───────────────────────────────────────────


class TestExtractSubParams:
    """测试 _collect_strategy_params 函数（已合并至 backtest_execution）"""

    def test_extract_macross_params(self):
        """从 strategy_params 提取 MACross 参数到扁平字典"""
        from backend.src.apps.backtest.infrastructure.backtest_execution import _collect_strategy_params
        from backend.src.shared.schemas.backtest import MACrossParams

        sp = StrategyParams(macross=MACrossParams(fast_period=10, slow_period=30))
        req = BacktestRequest(
            symbol="000001.SZ",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy="test",
            strategy_params=sp,
        )
        result = _collect_strategy_params(req)
        assert result["fast_period"] == 10
        assert result["slow_period"] == 30

    def test_extract_grid_params(self):
        """从 strategy_params 提取 Grid 参数到扁平字典"""
        from backend.src.apps.backtest.infrastructure.backtest_execution import _collect_strategy_params

        sp = StrategyParams(grid=GridParams(grid_size=0.02, grid_count=10, upper_price=15.0, lower_price=10.0))
        req = BacktestRequest(
            symbol="000001.SZ",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy="test",
            strategy_params=sp,
        )
        result = _collect_strategy_params(req)
        assert result["grid_size"] == 0.02
        assert result["grid_count"] == 10
        assert result["upper_price"] == 15.0
        assert result["lower_price"] == 10.0

    def test_extract_none_params(self):
        """strategy_params 子模型全为空时不抛异常"""
        from backend.src.apps.backtest.infrastructure.backtest_execution import _collect_strategy_params

        sp = StrategyParams()
        req = BacktestRequest(
            symbol="000001.SZ",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy="test",
            strategy_params=sp,
        )
        result = _collect_strategy_params(req)
        assert isinstance(result, dict)

    def test_extract_multiple_sub_models(self):
        """同时提取多个子模型参数"""
        from backend.src.apps.backtest.infrastructure.backtest_execution import _collect_strategy_params
        from backend.src.shared.schemas.backtest import MACrossParams, RiskParams

        sp = StrategyParams(
            macross=MACrossParams(fast_period=5, slow_period=20),
            risk=RiskParams(use_stop=True, atr_mult_stoploss=2.0),
        )
        req = BacktestRequest(
            symbol="000001.SZ",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy="test",
            strategy_params=sp,
        )
        result = _collect_strategy_params(req)
        assert result["fast_period"] == 5
        assert result["slow_period"] == 20
        assert result["use_stop"] is True
        assert result["atr_mult_stoploss"] == 2.0
