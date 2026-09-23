"""Gateway 实盘门槛校验测试"""

import pytest

from backend.src.shared.core.gateway_maturity import (
    GatewayMaturityValidator,
    StrategyMaturityError,
    validate_strategy_for_live,
)


class TestGatewayMaturityValidator:
    """测试 Gateway 实盘门槛校验器"""

    @pytest.fixture
    def validator(self):
        """创建校验器"""
        return GatewayMaturityValidator()

    def test_valid_strategy_with_good_metrics(self, validator):
        """测试满足所有条件的策略"""
        result = validator.check(
            strategy_id=1,
            strategy_status="live_ready",
            backtest_metrics={
                "sharpe": 1.5,
                "max_drawdown": -0.15,
                "win_rate": 0.55,
            },
        )
        assert result.is_valid is True
        assert result.strategy_id == 1
        assert result.current_status == "live_ready"

    def test_invalid_draft_status(self, validator):
        """测试草稿状态不允许实盘"""
        result = validator.check(
            strategy_id=2,
            strategy_status="draft",
        )
        assert result.is_valid is False
        assert "draft" in result.message
        assert "live_ready" in result.message

    def test_invalid_backtesting_status(self, validator):
        """测试回测中状态不允许实盘"""
        result = validator.check(
            strategy_id=3,
            strategy_status="backtesting",
        )
        assert result.is_valid is False
        assert "backtesting" in result.message

    def test_invalid_low_sharpe(self, validator):
        """测试 Sharpe 比率过低"""
        result = validator.check(
            strategy_id=4,
            strategy_status="live_ready",
            backtest_metrics={
                "sharpe": 0.8,  # 低于最低要求 1.0
                "max_drawdown": -0.15,
            },
        )
        assert result.is_valid is False
        assert "Sharpe" in result.message

    def test_invalid_high_drawdown(self, validator):
        """测试最大回撤过高"""
        result = validator.check(
            strategy_id=5,
            strategy_status="live_ready",
            backtest_metrics={
                "sharpe": 1.5,
                "max_drawdown": -0.25,  # 超过 -20% 限制
            },
        )
        assert result.is_valid is False
        assert "回撤" in result.message or "drawdown" in result.message.lower()

    def test_invalid_low_win_rate(self, validator):
        """测试胜率过低"""
        result = validator.check(
            strategy_id=6,
            strategy_status="live_ready",
            backtest_metrics={
                "sharpe": 1.5,
                "max_drawdown": -0.15,
                "win_rate": 0.3,  # 低于 40%
            },
        )
        assert result.is_valid is False
        assert "胜率" in result.message or "win_rate" in result.message.lower()

    def test_no_backtest_metrics(self, validator):
        """测试无回测指标"""
        result = validator.check(
            strategy_id=7,
            strategy_status="live_ready",
        )
        assert result.is_valid is False
        assert "回测" in result.message

    def test_paper_status_with_good_metrics(self, validator):
        """测试模拟交易状态+良好指标可以通过验证"""
        # paper 状态 + 良好指标 = 可以通过验证（宽松模式）
        result = validator.check(
            strategy_id=8,
            strategy_status="paper",
            backtest_metrics={
                "sharpe": 1.5,
                "max_drawdown": -0.15,
            },
        )
        # paper 状态理论上应该通过（因为指标满足要求）
        assert result.is_valid is True

    def test_validate_or_raise_success(self, validator):
        """测试校验成功不抛异常"""
        result = validator.validate_or_raise(
            strategy_id=10,
            strategy_status="active",  # ACTIVE 也允许
            backtest_metrics={
                "sharpe": 2.0,
                "max_drawdown": -0.1,
            },
        )
        assert result.is_valid is True

    def test_validate_or_raise_raises_error(self, validator):
        """测试校验失败抛出异常"""
        with pytest.raises(StrategyMaturityError) as exc_info:
            validator.validate_or_raise(
                strategy_id=11,
                strategy_status="draft",
            )
        assert exc_info.value.strategy_id == 11
        assert "draft" in str(exc_info.value)

    def test_quick_validate_function(self):
        """测试快捷校验函数"""
        result = validate_strategy_for_live(
            strategy_id=100,
            strategy_status="live_ready",
            backtest_metrics={
                "sharpe": 1.5,
                "max_drawdown": -0.15,
            },
        )
        assert result.is_valid is True
        assert result.strategy_id == 100


class TestStrategyMaturityError:
    """测试策略成熟度异常"""

    def test_error_message(self):
        """测试异常消息格式化"""
        error = StrategyMaturityError(
            strategy_id=1,
            current_status="draft",
            required_status="live_ready",
        )
        assert "策略 1" in str(error)
        assert "draft" in str(error)
        assert "live_ready" in str(error)
        assert error.strategy_id == 1
        assert error.current_status == "draft"
        assert error.required_status == "live_ready"

    def test_custom_message(self):
        """测试自定义消息"""
        error = StrategyMaturityError(
            strategy_id=2,
            current_status="backtesting",
            required_status="pass",
            message="策略 2 正在回测中，请等待回测完成",
        )
        assert "正在回测中" in str(error)
