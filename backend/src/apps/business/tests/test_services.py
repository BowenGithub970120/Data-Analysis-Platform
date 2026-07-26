"""Business Domain Services Tests"""

import pytest

from backend.src.apps.business.domain.services import (
    BreakEvenCalculationParams,
    BreakEvenCalculationService,
)


class TestBreakEvenCalculationService:
    """BreakEvenCalculationService 测试"""

    def setup_method(self):
        """测试前准备"""
        self.service = BreakEvenCalculationService()
        self.default_params = BreakEvenCalculationParams(
            unit_price=50000.0,
            quantity=28.0,
            supplier_advance_ratio=0.6,
            tax_rate=0.2208,
            daily_interest_rate=0.000164,
            advance_payment_days=270,
            final_payment_days=180,
            tax_days=160,
            storage_days=180,
            storage_unit_cost=2.1,
            customs_fee=5500.0,
            joint_margin_ratio=0.1,
        )

    def test_intermediate_calculation(self):
        """测试中间变量计算"""
        results = self.service.calculate(self.default_params)

        # 总货值 = 50000 * 28 = 1400000
        assert results.intermediate.total_value == pytest.approx(1400000.0)

        # 供应商预付款 = 1400000 * 0.6 = 840000
        assert results.intermediate.supplier_advance == pytest.approx(840000.0)

        # 尾款 = 1400000 * 0.4 = 560000
        assert results.intermediate.final_payment == pytest.approx(560000.0)

        # 关税增值税 = 1400000 * 0.2208 = 309120
        assert results.intermediate.tax_amount == pytest.approx(309120.0)

        # 仓储成本 = 28 * 180 * 2.1 = 10584
        assert results.intermediate.storage_cost == pytest.approx(10584.0)

    def test_fund_cost_calculation(self):
        """测试资金成本计算"""
        results = self.service.calculate(self.default_params)

        # 预付款资金成本 = 840000 * 270 * 0.000164 = 37195.2
        assert results.fund_cost.advance_fund_cost == pytest.approx(37195.2)

        # 尾款资金成本 = 560000 * 180 * 0.000164 = 16531.2
        assert results.fund_cost.final_fund_cost == pytest.approx(16531.2)

        # 税金资金成本 = 309120 * 160 * 0.000164 = 8111.3088
        assert results.fund_cost.tax_fund_cost == pytest.approx(8111.3088)

        # 总资金成本
        assert results.fund_cost.total_fund_cost == pytest.approx(
            results.fund_cost.advance_fund_cost + results.fund_cost.final_fund_cost + results.fund_cost.tax_fund_cost
        )

    def test_margin_calculation(self):
        """测试保证金计算"""
        results = self.service.calculate(self.default_params)

        # 联营保证金 = 1400000 * 0.1 = 140000
        assert results.margin.joint_margin == pytest.approx(140000.0)

        # 保证金利息收入 = 140000 * 180 * 0.000164 = 4132.8
        assert results.margin.margin_income == pytest.approx(4132.8)

    def test_profit_calculation(self):
        """测试盈亏分析"""
        results = self.service.calculate(self.default_params)

        # 联营收益 = (1400000 + 0) * 0.045 = 63000
        assert results.profit.operating_income == pytest.approx(63000.0)

        # 委托业务收益 = 1400000 * 0.035 = 49000
        assert results.profit.entrusted_income == pytest.approx(49000.0)

        # 总收益
        assert results.profit.total_income == pytest.approx(
            results.profit.operating_income + results.profit.entrusted_income
        )

    def test_total_cost_calculation(self):
        """测试总成本计算"""
        results = self.service.calculate(self.default_params)

        expected_total_cost = (
            results.intermediate.total_value
            + results.fund_cost.total_fund_cost
            + results.intermediate.storage_cost
            + self.default_params.customs_fee
            - results.margin.margin_income
        )

        assert results.total_cost == pytest.approx(expected_total_cost)

    def test_break_even_point(self):
        """测试盈亏平衡点"""
        results = self.service.calculate(self.default_params)

        # 盈亏平衡点 = 总成本 / 单价
        expected = results.total_cost / self.default_params.unit_price
        assert results.break_even_point == pytest.approx(expected)

    def test_profit_margin(self):
        """测试利润率"""
        results = self.service.calculate(self.default_params)

        expected_margin = results.profit.total_income / results.total_cost
        assert results.profit_margin == pytest.approx(expected_margin)

    def test_zero_unit_price(self):
        """测试单价为0的处理"""
        params = BreakEvenCalculationParams(
            unit_price=0.0,
            quantity=28.0,
        )

        results = self.service.calculate(params)

        # 避免除以0
        assert results.break_even_point == 0.0

    def test_to_dict(self):
        """测试转换为字典"""
        results = self.service.calculate(self.default_params)
        result_dict = results.to_dict()

        assert "intermediate" in result_dict
        assert "fund_cost" in result_dict
        assert "margin" in result_dict
        assert "profit" in result_dict
        assert "total_cost" in result_dict
        assert "break_even_point" in result_dict
        assert "profit_margin" in result_dict
