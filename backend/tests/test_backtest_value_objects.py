"""
回测模块 - 值对象扩展测试

测试回测上下文的值对象（边缘情况和错误处理）。
"""

from decimal import Decimal

import pytest

from backend.src.apps.backtest.domain.value_objects import BacktestConfig, Commission, Percent


class TestPercentEdgeCases:
    """测试百分比值对象边缘情况"""

    def test_zero_percent(self):
        """测试0%"""
        p = Percent(0.0)
        assert p.value == Decimal("0.0")
        assert str(p) == "0.00%"

    def test_negative_percent(self):
        """测试负百分比"""
        p = Percent(-0.15)
        assert p.value == Decimal("-0.15")
        assert str(p) == "-15.00%"

    def test_hundred_percent(self):
        """测试100%"""
        p = Percent(1.0)
        assert p.value == Decimal("1.0")
        assert str(p) == "100.00%"

    def test_from_percent(self):
        """测试从百分比数值创建"""
        p = Percent.from_percent(15.0)
        assert p.value == Decimal("0.15")

    def test_from_bps(self):
        """测试从基点创建"""
        p = Percent.from_bps(1500)
        assert p.value == Decimal("0.15")

    def test_to_bps(self):
        """测试转换为基点"""
        p = Percent(0.15)
        assert p.to_bps() == 1500

    def test_add_percent(self):
        """测试百分比相加"""
        p1 = Percent(0.15)
        p2 = Percent(0.10)
        result = p1 + p2
        assert result.value == Decimal("0.25")

    def test_subtract_percent(self):
        """测试百分比相减"""
        p1 = Percent(0.15)
        p2 = Percent(0.10)
        result = p1 - p2
        assert result.value == Decimal("0.05")

    def test_multiply_percent(self):
        """测试百分比相乘"""
        p = Percent(0.15)
        result = p * 2
        assert result.value == Decimal("0.30")

    def test_comparison(self):
        """测试比较操作"""
        p1 = Percent(0.15)
        p2 = Percent(0.10)
        assert p1 > p2
        assert p2 < p1
        assert p1 >= p2
        assert p2 <= p1
        assert p1 != p2

    def test_equality(self):
        """测试相等性"""
        p1 = Percent(0.15)
        p2 = Percent(0.15)
        assert p1 == p2
        assert hash(p1) == hash(p2)


class TestCommissionEdgeCases:
    """测试佣金值对象边缘情况"""

    def test_zero_commission(self):
        """测试0佣金"""
        c = Commission(rate=Decimal("0.0"))
        assert c.rate == Decimal("0.0")
        assert c.calculate(10000) == 5.0  # 最低佣金

    def test_high_commission(self):
        """测试高佣金"""
        c = Commission(rate=Decimal("0.01"))
        assert c.calculate(10000) == 100.0  # 100 > 5，所以不触发最低佣金

    def test_stamp_duty(self):
        """测试印花税（卖出）"""
        c = Commission(stamp_duty=Decimal("0.001"))
        # 买入，不收印花税
        assert c.calculate(10000, is_sell=False) == 5.0  # 10000 * 0.0003 = 3 < 5
        # 卖出，收印花税
        result = c.calculate(10000, is_sell=True)
        assert result == 5.0 + 10.0  # 佣金5 + 印花税10

    def test_negative_rate(self):
        """测试负佣金费率（应该报错）"""
        with pytest.raises(ValueError):
            Commission(rate=Decimal("-0.001"))

    def test_negative_min_commission(self):
        """测试负最低佣金（应该报错）"""
        with pytest.raises(ValueError):
            Commission(min_commission=Decimal("-1.0"))

    def test_negative_stamp_duty(self):
        """测试负印花税（应该报错）"""
        with pytest.raises(ValueError):
            Commission(stamp_duty=Decimal("-0.001"))


class TestBacktestConfigEdgeCases:
    """测试回测配置值对象边缘情况"""

    def test_zero_initial_capital(self):
        """测试初始资金为0（应该报错）"""
        with pytest.raises(ValueError):
            BacktestConfig(initial_capital=0.0)

    def test_negative_initial_capital(self):
        """测试负初始资金（应该报错）"""
        with pytest.raises(ValueError):
            BacktestConfig(initial_capital=-1000.0)

    def test_invalid_slippage(self):
        """测试无效滑点（应该报错）"""
        with pytest.raises(ValueError):
            BacktestConfig(slippage=-0.1)

        with pytest.raises(ValueError):
            BacktestConfig(slippage=1.5)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
