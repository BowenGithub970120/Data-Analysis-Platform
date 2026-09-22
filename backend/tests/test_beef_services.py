"""
Tests for backend/services/break_even_service.py
=================================================

使用 unittest.mock.patch 隔离 BreakEvenRepository 依赖。
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from backend.src.apps.backtest.infrastructure.break_even_service import (
    BreakEvenService,
    get_break_even_service,
    init_db,
)
from backend.src.shared.schemas.break_even import CalculationParams


@pytest.fixture
def svc() -> BreakEvenService:
    return BreakEvenService()


class TestBreakEvenServiceCalculate:
    """BreakEvenService.calculate 核心计算逻辑测试。"""

    def test_calculate_basic(self, svc: BreakEvenService):
        """使用默认参数执行完整计算，验证各子结果存在且数值合理。"""
        params = CalculationParams()
        result = svc.calculate(params)

        assert result.intermediate.total_value == pytest.approx(50000 * 28)
        assert result.intermediate.supplier_advance == pytest.approx(50000 * 28 * 0.6)
        assert result.fund_cost.total_fund_cost > 0
        assert result.margin.joint_margin > 0
        assert result.total_cost > 0
        assert result.profit_analysis.break_even_rate >= 0
        assert result.entrusted.entrusted_income >= 0

    def test_calculate_zero_quantity(self, svc: BreakEvenService):
        """数量为0时 total_value=0，后续计算不崩溃。"""
        params = CalculationParams(quantity=0)
        result = svc.calculate(params)
        assert result.intermediate.total_value == 0
        # break_even_rate 安全处理（分母为0时返回0）
        assert result.profit_analysis.break_even_rate == 0

    def test_calculate_with_custom_params(self, svc: BreakEvenService):
        """自定义参数（高利率、多数量）。"""
        params = CalculationParams(
            unit_price=100000,
            quantity=10,
            daily_interest_rate=0.0003,
            customs_fee=10000,
        )
        result = svc.calculate(params)
        assert result.intermediate.total_value == 1_000_000
        assert result.total_cost > 1_000_000
        assert result.fund_cost.total_fund_cost > 0


class TestBreakEvenServiceCRUD:
    """BreakEvenService CRUD 操作测试。"""

    def test_init_db_calls_repo(self, svc: BreakEvenService):
        """init_db 转发到仓库层。"""
        with patch.object(svc._repo, "init_db") as mock_init:
            svc.init_db()
            mock_init.assert_called_once()

    def test_list_scenarios_empty(self, svc: BreakEvenService):
        """无方案时返回空列表。"""
        with patch.object(svc._repo, "list_scenarios", return_value=[]):
            result = svc.list_scenarios("user_001")
            assert result["success"] is True
            assert result["data"] == []

    def test_list_scenarios_with_data(self, svc: BreakEvenService):
        """有方案时返回方案列表。"""
        scenarios = [{"id": "s1", "name": "方案A"}]
        with patch.object(svc._repo, "list_scenarios", return_value=scenarios):
            result = svc.list_scenarios("user_001")
            assert result["success"] is True
            assert len(result["data"]) == 1

    def test_get_scenario_not_found(self, svc: BreakEvenService):
        """方案不存在返回 None。"""
        with patch.object(svc._repo, "get_scenario", return_value=None):
            result = svc.get_scenario("user_001", "nonexistent")
            assert result is None

    def test_get_scenario_found(self, svc: BreakEvenService):
        """方案存在时返回包装结果。"""
        scenario = {"id": "s1", "name": "方案A"}
        with patch.object(svc._repo, "get_scenario", return_value=scenario):
            result = svc.get_scenario("user_001", "s1")
            assert result is not None
            assert result["success"] is True
            assert result["data"]["id"] == "s1"

    def test_create_scenario(self, svc: BreakEvenService):
        """创建方案：自动计算并调用仓库。"""
        with patch.object(svc._repo, "create_scenario", return_value={"id": "new_scenario"}):
            data = {
                "name": "新方案",
                "description": "测试",
                "unit_price": 50000,
                "quantity": 28,
            }
            result = svc.create_scenario("user_001", data)
            assert result["success"] is True
            assert result["data"]["id"] == "new_scenario"

    def test_update_scenario_not_found(self, svc: BreakEvenService):
        """更新不存在的方案返回 None。"""
        with patch.object(svc._repo, "get_scenario", return_value=None):
            result = svc.update_scenario("user_001", "nonexistent", {"name": "new"})
            assert result is None

    def test_update_scenario_no_calc_params_change(self, svc: BreakEvenService):
        """只更新 name 时不重算。"""
        current = {"id": "s1", "name": "旧名称", "unit_price": 50000, "quantity": 28}
        with (
            patch.object(svc._repo, "get_scenario", return_value=current),
            patch.object(svc._repo, "update_scenario", return_value={"id": "s1", "name": "新名称"}),
        ):
            result = svc.update_scenario("user_001", "s1", {"name": "新名称"})
            assert result is not None
            assert result["success"] is True

    def test_update_scenario_with_calc_params_change(self, svc: BreakEvenService):
        """修改计算参数时触发重算。"""
        current = {
            "id": "s1",
            "name": "方案",
            "advance_payment_days": 270,
            "final_payment_days": 180,
            "tax_days": 160,
            "storage_days": 180,
            "customs_storage_profit": 0,
            "dividend_ratio": 0.3,
            "joint_venture_rate": 0.045,
            "entrusted_rate": 0.035,
            "joint_margin_ratio": 0.1,
            "entrusted_margin_ratio": 0.2,
            "supplier_advance_ratio": 0.6,
            "tax_rate": 0.2208,
            "unit_price": 50000,
            "quantity": 28,
            "storage_unit_cost": 2.1,
            "customs_fee": 5500,
            "other_fees": 0,
            "daily_interest_rate": 0.000164,
        }
        with (
            patch.object(svc._repo, "get_scenario", return_value=current),
            patch.object(svc._repo, "update_scenario", return_value={"id": "s1"}),
        ):
            result = svc.update_scenario("user_001", "s1", {"unit_price": 60000})
            assert result is not None
            assert result["success"] is True

    def test_delete_scenario(self, svc: BreakEvenService):
        """删除方案。"""
        with patch.object(svc._repo, "delete_scenario", return_value=True):
            result = svc.delete_scenario("user_001", "s1")
            assert result is True


class TestBreakEvenServiceSingleton:
    """get_break_even_service 单例测试。"""

    def test_singleton_returns_same_instance(self):
        """多次调用返回同一实例。"""
        import backend.src.apps.backtest.infrastructure.break_even_service as mod

        # Reset singleton
        mod._break_even_service = None
        try:
            svc1 = get_break_even_service()
            svc2 = get_break_even_service()
            assert svc1 is svc2
        finally:
            mod._break_even_service = None

    def test_init_db_standalone(self):
        """init_db() 独立函数正常调用。"""
        with patch("backend.src.apps.backtest.infrastructure.break_even_service.BreakEvenRepository") as MockRepo:
            init_db()
            MockRepo.return_value.init_db.assert_called_once()
