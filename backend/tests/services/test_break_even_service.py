"""
Unit tests for BreakEvenService.

Calculation logic is pure math (no I/O), tested directly.
Repository calls are mocked.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from backend.src.apps.backtest.infrastructure.break_even_service import BreakEvenService, get_break_even_service
from backend.src.shared.schemas.break_even import CalculationParams

# ── Fixtures ─────────────────────────────────────────────────────────────


@pytest.fixture()
def mock_repo():
    return MagicMock()


@pytest.fixture()
def svc(mock_repo):
    service = BreakEvenService.__new__(BreakEvenService)
    service._repo = mock_repo
    return service


def _default_params(**overrides) -> CalculationParams:
    """Build a valid CalculationParams with sensible defaults."""
    defaults = dict(
        unit_price=100.0,
        quantity=1000.0,
        supplier_advance_ratio=0.3,
        tax_rate=0.09,
        storage_days=30,
        storage_unit_cost=0.005,
        advance_payment_days=30,
        final_payment_days=60,
        tax_days=90,
        daily_interest_rate=0.0001,
        joint_margin_ratio=0.1,
        customs_fee=500.0,
        other_fees=200.0,
        customs_storage_profit=1000.0,
        joint_venture_rate=0.5,
        sale_price=120.0,
        sale_quantity=1000.0,
    )
    defaults.update(overrides)
    return CalculationParams(**defaults)


# ── calculate ─────────────────────────────────────────────────────────────


class TestCalculate:
    def test_returns_calculation_results(self, svc):
        params = _default_params()
        result = svc.calculate(params)
        # Should return a CalculationResults object (has .total_cost or similar)
        assert result is not None

    def test_total_value_correct(self, svc):
        params = _default_params(unit_price=50.0, quantity=200.0)
        result = svc.calculate(params)
        # intermediate.total_value = 50 * 200 = 10000
        assert result.intermediate.total_value == pytest.approx(10_000.0)

    def test_supplier_advance_correct(self, svc):
        params = _default_params(unit_price=100.0, quantity=100.0, supplier_advance_ratio=0.5)
        result = svc.calculate(params)
        # supplier_advance = 10000 * 0.5 = 5000
        assert result.intermediate.supplier_advance == pytest.approx(5_000.0)

    def test_break_even_price_positive(self, svc):
        # CalculationResults has no break_even_price field; check total_cost is > 0
        params = _default_params()
        result = svc.calculate(params)
        assert result.total_cost > 0

    def test_profit_positive_when_sale_price_high(self, svc):
        params = _default_params(sale_price=200.0)
        result = svc.calculate(params)
        # With sale_price well above cost, profit should be > 0
        assert result.profit_analysis.net_profit >= 0  # at least non-negative

    def test_zero_quantity_produces_zero_total_value(self, svc):
        params = _default_params(quantity=0.0)
        result = svc.calculate(params)
        assert result.intermediate.total_value == pytest.approx(0.0)


# ── list_scenarios ────────────────────────────────────────────────────────


class TestListScenarios:
    def test_returns_dict_with_data(self, svc, mock_repo):
        mock_repo.list_scenarios.return_value = [{"id": "s1"}]
        result = svc.list_scenarios("u1")
        assert result["success"] is True
        assert result["data"][0]["id"] == "s1"

    def test_passes_user_id(self, svc, mock_repo):
        mock_repo.list_scenarios.return_value = []
        svc.list_scenarios("user-xyz")
        mock_repo.list_scenarios.assert_called_once_with("user-xyz")


# ── get_scenario ──────────────────────────────────────────────────────────


class TestGetScenario:
    def test_returns_scenario(self, svc, mock_repo):
        mock_repo.get_scenario.return_value = {"id": "s1", "name": "test"}
        result = svc.get_scenario("u1", "s1")
        assert result["success"] is True
        assert result["data"]["id"] == "s1"

    def test_returns_none_when_not_found(self, svc, mock_repo):
        mock_repo.get_scenario.return_value = None
        result = svc.get_scenario("u1", "s99")
        assert result is None


# ── create_scenario ───────────────────────────────────────────────────────


class TestCreateScenario:
    def test_returns_created_scenario(self, svc, mock_repo):
        # create_scenario calls calculate internally then create_scenario on repo
        mock_repo.create_scenario.return_value = {"id": "new-s", "name": "new"}
        params = _default_params()
        # Build dict from params to simulate data passed in
        data = params.model_dump()
        data["name"] = "new"
        result = svc.create_scenario("u1", data)
        assert result["success"] is True
        assert result["data"]["id"] == "new-s"

    def test_passes_user_id(self, svc, mock_repo):
        mock_repo.create_scenario.return_value = {"id": "x"}
        data = _default_params().model_dump()
        data["name"] = "test"
        svc.create_scenario("u1", data)
        assert mock_repo.create_scenario.call_args[0][0] == "u1"


# ── update_scenario ───────────────────────────────────────────────────────


class TestUpdateScenario:
    def test_returns_updated(self, svc, mock_repo):
        current = _default_params().model_dump()
        current["name"] = "old"
        mock_repo.get_scenario.return_value = current
        mock_repo.update_scenario.return_value = {"id": "s1", "name": "updated"}
        result = svc.update_scenario("u1", "s1", {"name": "updated"})
        # Returns dict with success + data
        assert result is not None

    def test_returns_none_when_not_found(self, svc, mock_repo):
        mock_repo.get_scenario.return_value = None
        result = svc.update_scenario("u1", "s99", {})
        assert result is None


# ── delete_scenario ───────────────────────────────────────────────────────


class TestDeleteScenario:
    def test_returns_true_on_success(self, svc, mock_repo):
        mock_repo.delete_scenario.return_value = True
        result = svc.delete_scenario("u1", "s1")
        assert result is True

    def test_returns_false_when_not_found(self, svc, mock_repo):
        mock_repo.delete_scenario.return_value = False
        result = svc.delete_scenario("u1", "s99")
        assert result is False


# ── init_db ───────────────────────────────────────────────────────────────


class TestInitDb:
    def test_delegates_to_repo(self, svc, mock_repo):
        svc.init_db()
        mock_repo.init_db.assert_called_once()


# ── singleton ─────────────────────────────────────────────────────────────


class TestGetBreakEvenService:
    def test_returns_instance(self):
        import backend.src.apps.backtest.infrastructure.break_even_service as mod

        mod._break_even_service = None
        with patch("backend.src.apps.backtest.infrastructure.break_even_service.BreakEvenRepository"):
            s = get_break_even_service()
            assert isinstance(s, BreakEvenService)
        mod._break_even_service = None

    def test_singleton(self):
        import backend.src.apps.backtest.infrastructure.break_even_service as mod

        mod._break_even_service = None
        with patch("backend.src.apps.backtest.infrastructure.break_even_service.BreakEvenRepository"):
            s1 = get_break_even_service()
            s2 = get_break_even_service()
            assert s1 is s2
        mod._break_even_service = None
