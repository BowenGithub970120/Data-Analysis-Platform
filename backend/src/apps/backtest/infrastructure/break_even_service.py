"""
Break-Even Service Layer
========================
Break-Even 业务域的服务层（Service），封装计算逻辑和业务编排。

层级：Service 层
依赖：BreakEvenRepository, backend.src.shared.schemas.break_even
"""

from __future__ import annotations

from backend.src.apps.backtest.infrastructure.break_even_repository import BreakEvenRepository
from backend.src.shared.schemas.break_even import (
    CalculationParams,
    CalculationResults,
    EntrustedResults,
    FundCostResults,
    IntermediateResults,
    MarginResults,
    ProfitAnalysisResults,
)


class BreakEvenService:
    """Break-Even 业务逻辑编排层。"""

    def __init__(self) -> None:
        self._repo = BreakEvenRepository()

    # ── 初始化 ──────────────────────────────────────────────────────────────

    def init_db(self) -> None:
        """初始化数据库。"""
        self._repo.init_db()

    # ── 计算 ─────────────────────────────────────────────────────────────────

    def calculate(self, params: CalculationParams) -> CalculationResults:
        """执行盈亏平衡计算。"""
        # 1. 中间变量
        total_value = params.unit_price * params.quantity
        supplier_advance = total_value * params.supplier_advance_ratio
        final_payment = total_value * (1 - params.supplier_advance_ratio)
        tax_amount = total_value * params.tax_rate
        storage_cost = params.quantity * params.storage_days * params.storage_unit_cost

        intermediate = IntermediateResults(
            total_value=total_value,
            supplier_advance=supplier_advance,
            final_payment=final_payment,
            tax_amount=tax_amount,
            storage_cost=storage_cost,
        )

        # 2. 资金成本
        advance_fund_cost = supplier_advance * params.advance_payment_days * params.daily_interest_rate
        final_fund_cost = final_payment * params.final_payment_days * params.daily_interest_rate
        tax_fund_cost = tax_amount * params.tax_days * params.daily_interest_rate
        total_fund_cost = advance_fund_cost + final_fund_cost + tax_fund_cost

        fund_cost = FundCostResults(
            advance_fund_cost=advance_fund_cost,
            final_fund_cost=final_fund_cost,
            tax_fund_cost=tax_fund_cost,
            total_fund_cost=total_fund_cost,
        )

        # 3. 保证金
        joint_margin = total_value * params.joint_margin_ratio
        margin_income = joint_margin * params.storage_days * params.daily_interest_rate

        margin = MarginResults(joint_margin=joint_margin, margin_income=margin_income)

        # 4. 总成本
        total_cost = (
            total_value + total_fund_cost + storage_cost + params.customs_fee + params.other_fees - margin_income
        )

        # 5. 盈亏分析
        operating_income = (total_value + params.customs_storage_profit) * params.joint_venture_rate
        break_even_rate = (
            ((total_fund_cost - margin_income) / (total_value + operating_income)) * 100
            if (total_value + operating_income) > 0
            else 0
        )
        company_profit = (total_value + params.customs_storage_profit) * params.dividend_ratio
        partner_profit = (total_value + params.customs_storage_profit) * (1 - params.dividend_ratio)
        net_profit = company_profit - total_fund_cost + margin_income

        profit_analysis = ProfitAnalysisResults(
            break_even_rate=break_even_rate,
            operating_income=operating_income,
            company_profit=company_profit,
            partner_profit=partner_profit,
            net_profit=net_profit,
        )

        # 6. 委托业务
        entrusted_income = total_value * params.entrusted_rate
        entrusted_margin = total_value * params.entrusted_margin_ratio
        entrusted_margin_income = entrusted_margin * params.storage_days * params.daily_interest_rate

        entrusted = EntrustedResults(
            entrusted_income=entrusted_income,
            entrusted_margin=entrusted_margin,
            entrusted_margin_income=entrusted_margin_income,
        )

        return CalculationResults(
            intermediate=intermediate,
            fund_cost=fund_cost,
            margin=margin,
            total_cost=total_cost,
            profit_analysis=profit_analysis,
            entrusted=entrusted,
        )

    # ── CRUD ─────────────────────────────────────────────────────────────────

    def list_scenarios(self, user_id: str) -> dict:
        """获取用户所有方案。"""
        scenarios = self._repo.list_scenarios(user_id)
        return {"success": True, "data": scenarios}

    def get_scenario(self, user_id: str, scenario_id: str) -> dict | None:
        """获取单个方案。"""
        scenario = self._repo.get_scenario(scenario_id, user_id)
        if not scenario:
            return None
        return {"success": True, "data": scenario}

    def create_scenario(self, user_id: str, data: dict) -> dict:
        """创建新方案（自动计算）。"""
        params = CalculationParams(**{k: v for k, v in data.items() if k not in ("name", "description")})
        results = self.calculate(params)
        created = self._repo.create_scenario(user_id, data, results.model_dump())
        return {"success": True, "data": created}

    def update_scenario(self, user_id: str, scenario_id: str, data: dict) -> dict | None:
        """更新方案（参数变更时自动重算）。"""
        current = self._repo.get_scenario(scenario_id, user_id)
        if not current:
            return None

        # 合并更新值
        merged = {**current, **{k: v for k, v in data.items() if v is not None}}

        # 检查是否有计算参数变更
        calc_params_changed = any(
            k in data and data[k] is not None
            for k in [
                "advance_payment_days",
                "final_payment_days",
                "tax_days",
                "storage_days",
                "customs_storage_profit",
                "dividend_ratio",
                "joint_venture_rate",
                "entrusted_rate",
                "joint_margin_ratio",
                "entrusted_margin_ratio",
                "supplier_advance_ratio",
                "tax_rate",
                "unit_price",
                "quantity",
                "storage_unit_cost",
                "customs_fee",
                "other_fees",
                "daily_interest_rate",
            ]
        )

        calculated_results = None
        if calc_params_changed:
            params = CalculationParams(**{k: merged.get(k) for k in CalculationParams.model_fields})
            calculated_results = self.calculate(params).model_dump()

        updated = self._repo.update_scenario(scenario_id, user_id, data, calculated_results)
        if not updated:
            return None
        return {"success": True, "data": updated}

    def delete_scenario(self, user_id: str, scenario_id: str) -> bool:
        """删除方案。"""
        return self._repo.delete_scenario(scenario_id, user_id)


# ── 全局 Service 实例 ────────────────────────────────────────────────────────


_break_even_service: BreakEvenService | None = None


def get_break_even_service() -> BreakEvenService:
    """BreakEvenService 单例（用于 FastAPI 依赖注入）。"""
    global _break_even_service
    if _break_even_service is None:
        _break_even_service = BreakEvenService()
    return _break_even_service


# ── 迁移辅助 ─────────────────────────────────────────────────────────────────


def init_db() -> None:
    """初始化数据库（向后兼容）。"""
    repo = BreakEvenRepository()
    repo.init_db()
