"""测试回测值对象 - Percent, Commission, BacktestConfig

覆盖 src/apps/backtest/domain/value_objects.py 的所有类和方法。
"""

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.src.apps.backtest.domain.value_objects import (
    BacktestConfig,
    Commission,
    Percent,
)


class TestPercent:
    """测试 Percent 值对象"""

    # ── 构造与类型转换 ──────────────────────────────────────────────

    def test_construct_from_decimal(self):
        """测试从 Decimal 构造"""
        p = Percent(Decimal("0.15"))
        assert p.value == Decimal("0.15")

    def test_construct_from_float(self):
        """测试从 float 构造"""
        p = Percent(0.15)
        assert p.value == Decimal("0.15")

    def test_construct_from_int(self):
        """测试从 int 构造"""
        p = Percent(1)
        assert p.value == Decimal("1")

    def test_post_init_converts_to_decimal(self):
        """测试 __post_init__ 将其他数值类型转换为 Decimal"""
        p = Percent(0.123456)
        assert isinstance(p.value, Decimal)

    # ── 字符串表示 ────────────────────────────────────────────────

    def test_str(self):
        """测试 __str__"""
        p = Percent(Decimal("0.15"))
        assert str(p) == "15.00%"

    def test_repr(self):
        """测试 __repr__"""
        p = Percent(Decimal("0.15"))
        assert repr(p) == "Percent(Decimal('0.15'))"

    # ── 比较运算 ──────────────────────────────────────────────────

    def test_eq_same_value(self):
        """测试相等（相同值）"""
        p1 = Percent(Decimal("0.15"))
        p2 = Percent(Decimal("0.15"))
        assert p1 == p2

    def test_eq_different_value(self):
        """测试相等（不同值）"""
        p1 = Percent(Decimal("0.15"))
        p2 = Percent(Decimal("0.20"))
        assert p1 != p2

    def test_eq_with_float(self):
        """测试与 float 的相等性检查（应该返回 False）"""
        p = Percent(Decimal("0.15"))
        assert (p == 0.15) is False

    def test_lt(self):
        """测试小于"""
        p1 = Percent(Decimal("0.10"))
        p2 = Percent(Decimal("0.20"))
        assert p1 < p2

    def test_lt_invalid_type(self):
        """测试小于（无效类型）- Python 3 会抛出 TypeError"""
        p = Percent(Decimal("0.15"))
        with pytest.raises(TypeError):
            _ = p < "invalid"

    def test_le(self):
        """测试小于等于"""
        p1 = Percent(Decimal("0.15"))
        p2 = Percent(Decimal("0.15"))
        assert p1 <= p2
        p3 = Percent(Decimal("0.10"))
        assert p3 <= p1

    def test_gt(self):
        """测试大于"""
        p1 = Percent(Decimal("0.20"))
        p2 = Percent(Decimal("0.10"))
        assert p1 > p2

    def test_gt_invalid_type(self):
        """测试大于（无效类型）- Python 3 会抛出 TypeError"""
        p = Percent(Decimal("0.15"))
        with pytest.raises(TypeError):
            _ = p > "invalid"

    def test_ge(self):
        """测试大于等于"""
        p1 = Percent(Decimal("0.20"))
        p2 = Percent(Decimal("0.20"))
        assert p1 >= p2
        p3 = Percent(Decimal("0.25"))
        assert p3 >= p1

    # ── 哈希 ─────────────────────────────────────────────────────

    def test_hash(self):
        """测试 __hash__"""
        p1 = Percent(Decimal("0.15"))
        p2 = Percent(Decimal("0.15"))
        assert hash(p1) == hash(p2)

    # ── 算术运算 ─────────────────────────────────────────────────

    def test_add_percent(self):
        """测试加法（Percent + Percent）"""
        p1 = Percent(Decimal("0.10"))
        p2 = Percent(Decimal("0.05"))
        result = p1 + p2
        assert result.value == Decimal("0.15")

    def test_add_float(self):
        """测试加法（Percent + float）"""
        p = Percent(Decimal("0.10"))
        result = p + 0.05
        assert result.value == Decimal("0.15")

    def test_add_invalid_type(self):
        """测试加法（无效类型）- Python 3 会抛出 TypeError"""
        p = Percent(Decimal("0.10"))
        with pytest.raises(TypeError):
            _ = p + "invalid"

    def test_sub_percent(self):
        """测试减法（Percent - Percent）"""
        p1 = Percent(Decimal("0.15"))
        p2 = Percent(Decimal("0.05"))
        result = p1 - p2
        assert result.value == Decimal("0.10")

    def test_sub_float(self):
        """测试减法（Percent - float）"""
        p = Percent(Decimal("0.15"))
        result = p - 0.05
        assert result.value == Decimal("0.10")

    def test_sub_invalid_type(self):
        """测试减法（无效类型）- Python 3 会抛出 TypeError"""
        p = Percent(Decimal("0.15"))
        with pytest.raises(TypeError):
            _ = p - "invalid"

    def test_mul_float(self):
        """测试乘法（Percent * float）"""
        p = Percent(Decimal("0.10"))
        result = p * 2.0
        assert result.value == Decimal("0.20")

    def test_mul_invalid_type(self):
        """测试乘法（无效类型）- Python 3 会抛出 TypeError"""
        p = Percent(Decimal("0.10"))
        with pytest.raises(TypeError):
            _ = p * "invalid"

    # ── 转换方法 ─────────────────────────────────────────────────

    def test_to_percent(self):
        """测试转换为百分比数值"""
        p = Percent(Decimal("0.15"))
        assert p.to_percent() == 15.0

    def test_to_percent_string(self):
        """测试转换为百分比字符串"""
        p = Percent(Decimal("0.15345"))
        assert p.to_percent_string() == "15.35%"

    def test_to_bps(self):
        """测试转换为基点"""
        p = Percent(Decimal("0.15"))
        assert p.to_bps() == 1500

    def test_to_bps_string(self):
        """测试转换为基点字符串"""
        p = Percent(Decimal("0.15"))
        assert p.to_bps_string() == "1500 bps"

    def test_to_decimal(self):
        """测试转换为 Decimal"""
        p = Percent(Decimal("0.15"))
        assert p.to_decimal() == Decimal("0.15")

    # ── 工厂方法 ─────────────────────────────────────────────────

    def test_from_percent(self):
        """测试从百分比数值创建"""
        p = Percent.from_percent(15.0)
        assert p.value == Decimal("0.15")

    def test_from_bps(self):
        """测试从基点创建"""
        p = Percent.from_bps(1500)
        assert p.value == Decimal("0.15")

    def test_zero_percent(self):
        """测试零百分比"""
        p = Percent(Decimal("0"))
        assert p.to_percent() == 0.0

    def test_full_percent(self):
        """测试 100%"""
        p = Percent(Decimal("1"))
        assert p.to_percent() == 100.0


class TestCommission:
    """测试 Commission 值对象"""

    def test_default_values(self):
        """测试默认值"""
        c = Commission()
        assert c.rate == Decimal("0.0003")
        assert c.min_commission == Decimal("5.0")
        assert c.stamp_duty == Decimal("0.001")

    def test_custom_values(self):
        """测试自定义值"""
        c = Commission(rate=0.0002, min_commission=10.0, stamp_duty=0.002)
        assert c.rate == Decimal("0.0002")
        assert c.min_commission == Decimal("10.0")
        assert c.stamp_duty == Decimal("0.002")

    def test_negative_rate_raises(self):
        """测试负佣金费率抛出异常"""
        with pytest.raises(ValueError, match="rate 不能为负数"):
            Commission(rate=-0.001)

    def test_negative_min_commission_raises(self):
        """测试负最低佣金抛出异常"""
        with pytest.raises(ValueError, match="min_commission 不能为负数"):
            Commission(min_commission=-1.0)

    def test_negative_stamp_duty_raises(self):
        """测试负印花税抛出异常"""
        with pytest.raises(ValueError, match="stamp_duty 不能为负数"):
            Commission(stamp_duty=-0.001)

    def test_calculate_buy_normal(self):
        """测试计算买入佣金（正常情况）"""
        c = Commission(rate=Decimal("0.0003"), min_commission=Decimal("5.0"))
        # 10000 * 0.0003 = 3, 小于最低佣金5
        result = c.calculate(10000, is_sell=False)
        assert result == 5.0

    def test_calculate_buy_high_value(self):
        """测试计算买入佣金（高价值）"""
        c = Commission(rate=Decimal("0.0003"), min_commission=Decimal("5.0"))
        # 100000 * 0.0003 = 30, 大于最低佣金5
        result = c.calculate(100000, is_sell=False)
        assert abs(result - 30.0) < 0.001  # 浮点精度

    def test_calculate_sell_with_stamp_duty(self):
        """测试计算卖出佣金（含印花税）"""
        c = Commission(rate=Decimal("0.0003"), min_commission=Decimal("5.0"), stamp_duty=Decimal("0.001"))
        # (100000 * 0.0003) + (100000 * 0.001) = 30 + 100 = 130
        result = c.calculate(100000, is_sell=True)
        assert result == 130.0

    def test_post_init_converts_types(self):
        """测试 __post_init__ 转换类型"""
        c = Commission(rate=0.0003, min_commission=5, stamp_duty=0.001)
        assert isinstance(c.rate, Decimal)
        assert isinstance(c.min_commission, Decimal)
        assert isinstance(c.stamp_duty, Decimal)


class TestBacktestConfig:
    """测试 BacktestConfig 值对象"""

    def test_default_values(self):
        """测试默认值"""
        config = BacktestConfig()
        assert config.initial_capital == 1000000.0
        assert config.slippage == 0.0
        assert config.execution_mode == "default"
        assert config.position_size == 100
        assert isinstance(config.commission, Commission)

    def test_custom_values(self):
        """测试自定义值"""
        custom_commission = Commission(rate=Decimal("0.0002"))
        config = BacktestConfig(
            initial_capital=500000.0,
            commission=custom_commission,
            slippage=0.001,
            execution_mode="fast",
            position_size=200,
        )
        assert config.initial_capital == 500000.0
        assert config.commission.rate == Decimal("0.0002")
        assert config.slippage == 0.001
        assert config.execution_mode == "fast"
        assert config.position_size == 200

    def test_zero_initial_capital_raises(self):
        """测试零初始资金抛出异常"""
        with pytest.raises(ValueError, match="初始资金必须大于0"):
            BacktestConfig(initial_capital=0.0)

    def test_negative_initial_capital_raises(self):
        """测试负初始资金抛出异常"""
        with pytest.raises(ValueError, match="初始资金必须大于0"):
            BacktestConfig(initial_capital=-1000.0)

    def test_negative_slippage_raises(self):
        """测试负滑点抛出异常"""
        with pytest.raises(ValueError, match="滑点必须在 0-1 之间"):
            BacktestConfig(slippage=-0.1)

    def test_slippage_greater_than_one_raises(self):
        """测试大于1的滑点抛出异常"""
        with pytest.raises(ValueError, match="滑点必须在 0-1 之间"):
            BacktestConfig(slippage=1.5)

    def test_valid_slippage_boundaries(self):
        """测试有效的滑点边界值"""
        config0 = BacktestConfig(slippage=0.0)
        assert config0.slippage == 0.0
        config1 = BacktestConfig(slippage=1.0)
        assert config1.slippage == 1.0

    def test_immutable_via_frozen_dataclass(self):
        """测试不可变性（frozen=True）"""
        config = BacktestConfig(initial_capital=1000000.0)
        with pytest.raises(AttributeError):
            config.initial_capital = 2000000.0

    def test_repr(self):
        """测试 __repr__"""
        config = BacktestConfig(initial_capital=1000000.0)
        assert "BacktestConfig" in repr(config)
        assert "1000000.0" in repr(config)
