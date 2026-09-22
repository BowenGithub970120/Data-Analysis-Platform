"""测试 BreakEvenService 计算逻辑

覆盖 backend/services/break_even_service.py 的 calculate() 方法及 CRUD 操作。
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.src.apps.backtest.infrastructure.break_even_service import BreakEvenService
from backend.src.shared.schemas.break_even import CalculationParams


class TestBreakEvenService(unittest.TestCase):
    """BreakEvenService 测试"""

    def setUp(self):
        """Mock Repository 注入"""
        self.mock_repo = MagicMock()
        with patch(
            "backend.src.apps.backtest.infrastructure.break_even_service.BreakEvenRepository",
            return_value=self.mock_repo,
        ):
            self.service = BreakEvenService()

    def test_calculate_basic(self):
        """基础参数计算"""
        params = CalculationParams(
            unit_price=50000,
            quantity=28,
            supplier_advance_ratio=0.6,
            tax_rate=0.2208,
            storage_days=180,
            storage_unit_cost=2.1,
            customs_fee=5500,
            other_fees=0,
            daily_interest_rate=0.000164,
            advance_payment_days=270,
            final_payment_days=180,
            tax_days=160,
            customs_storage_profit=0,
            dividend_ratio=0.3,
            joint_venture_rate=0.045,
            entrusted_rate=0.035,
            joint_margin_ratio=0.1,
            entrusted_margin_ratio=0.2,
        )
        result = self.service.calculate(params)

        # 验证中间结果
        assert result.intermediate.total_value == 50000 * 28  # 1,400,000
        assert result.intermediate.supplier_advance == 50000 * 28 * 0.6  # 840,000
        assert result.intermediate.final_payment == 50000 * 28 * 0.4  # 560,000
        assert result.intermediate.tax_amount == 50000 * 28 * 0.2208  # 309,120

        # 验证总成本 > 0
        assert result.total_cost > 0

        # 验证盈亏分析
        assert "break_even_rate" in result.profit_analysis.model_dump()

    def test_calculate_zero_total_value(self):
        """零货值参数计算（边界条件）"""
        params = CalculationParams(
            unit_price=0,
            quantity=0,
        )
        result = self.service.calculate(params)
        assert result.intermediate.total_value == 0
        assert result.profit_analysis.break_even_rate == 0

    def test_calculate_negative_profit_scenario(self):
        """负利润场景"""
        params = CalculationParams(
            unit_price=100,
            quantity=1,
            customs_fee=100000,
            other_fees=0,
            customs_storage_profit=-50000,
            storage_days=0,
        )
        result = self.service.calculate(params)
        assert result.total_cost > 0
        assert isinstance(result.profit_analysis.net_profit, float)

    def test_calculate_max_values(self):
        """最大参数值场景"""
        params = CalculationParams(
            unit_price=1_000_000,
            quantity=10000,
            advance_payment_days=365,
            storage_days=365,
            customs_fee=1_000_000,
            other_fees=500_000,
        )
        result = self.service.calculate(params)
        assert result.intermediate.total_value > 0
        assert result.fund_cost.total_fund_cost > 0

    def test_calculate_with_commission(self):
        """含清关仓储利润的计算"""
        params = CalculationParams(
            customs_storage_profit=100000,
            dividend_ratio=0.5,
            joint_venture_rate=0.1,
        )
        result = self.service.calculate(params)
        assert result.profit_analysis.operating_income > 0

    def test_init_db_calls_repo(self):
        """init_db 调用仓储方法"""
        self.service.init_db()
        self.mock_repo.init_db.assert_called_once()

    def test_list_scenarios(self):
        """list_scenarios 返回格式"""
        self.mock_repo.list_scenarios.return_value = []
        result = self.service.list_scenarios("user-001")
        assert result["success"] is True
        assert "data" in result
        self.mock_repo.list_scenarios.assert_called_once_with("user-001")

    def test_get_scenario_not_found(self):
        """get_scenario 不存在时返回 None"""
        self.mock_repo.get_scenario.return_value = None
        result = self.service.get_scenario("user-001", "non-existent-id")
        assert result is None

    def test_get_scenario_found(self):
        """get_scenario 存在时返回数据"""
        self.mock_repo.get_scenario.return_value = {"id": "s-001", "name": "Test"}
        result = self.service.get_scenario("user-001", "s-001")
        assert result is not None
        assert result["success"] is True
        assert result["data"]["id"] == "s-001"

    def test_create_scenario(self):
        """create_scenario 触发计算"""
        self.mock_repo.create_scenario.return_value = {"id": "new-scenario"}
        result = self.service.create_scenario(
            "user-001",
            {
                "name": "新方案",
                "unit_price": 50000,
                "quantity": 28,
            },
        )
        assert result["success"] is True
        assert result["data"]["id"] == "new-scenario"
        self.mock_repo.create_scenario.assert_called_once()

    def test_update_scenario_not_found(self):
        """update_scenario 不存在时返回 None"""
        self.mock_repo.get_scenario.return_value = None
        result = self.service.update_scenario("user-001", "non-existent", {})
        assert result is None

    def test_update_scenario_no_param_change(self):
        """update_scenario 仅更新名称时不重算"""
        self.mock_repo.get_scenario.return_value = {"id": "s-001", "name": "Old", "unit_price": 50000}
        self.mock_repo.update_scenario.return_value = {"id": "s-001", "name": "New"}
        result = self.service.update_scenario("user-001", "s-001", {"name": "New"})
        assert result is not None
        # calculate 不应被调用（因为参数未变）
        self.mock_repo.update_scenario.assert_called_once()

    def test_update_scenario_with_param_change(self):
        """update_scenario 参数变更时重算"""
        full_scenario = {
            "id": "s-001",
            "unit_price": 50000,
            "quantity": 28,
            "advance_payment_days": 270,
            "final_payment_days": 180,
            "tax_days": 160,
            "storage_days": 180,
            "storage_unit_cost": 2.1,
            "customs_fee": 5500,
            "other_fees": 0,
            "daily_interest_rate": 0.000164,
            "supplier_advance_ratio": 0.6,
            "tax_rate": 0.2208,
            "customs_storage_profit": 0,
            "dividend_ratio": 0.3,
            "joint_venture_rate": 0.045,
            "entrusted_rate": 0.035,
            "joint_margin_ratio": 0.1,
            "entrusted_margin_ratio": 0.2,
        }
        self.mock_repo.get_scenario.return_value = full_scenario
        self.mock_repo.update_scenario.return_value = {"id": "s-001", "unit_price": 60000}
        result = self.service.update_scenario("user-001", "s-001", {"unit_price": 60000})
        assert result is not None
        self.mock_repo.update_scenario.assert_called_once()

    def test_delete_scenario(self):
        """delete_scenario 返回 bool"""
        self.mock_repo.delete_scenario.return_value = True
        result = self.service.delete_scenario("user-001", "s-001")
        assert result is True
        self.mock_repo.delete_scenario.assert_called_once_with("s-001", "user-001")

    def test_delete_scenario_not_found(self):
        """delete_scenario 不存在时返回 False"""
        self.mock_repo.delete_scenario.return_value = False
        result = self.service.delete_scenario("user-001", "non-existent")
        assert result is False


if __name__ == "__main__":
    unittest.main()
