"""经营分析上下文 - 领域服务"""

from dataclasses import dataclass
from typing import Any


@dataclass
class BreakEvenCalculationParams:
    """盈亏平衡计算参数"""

    advance_payment_days: int = 270
    final_payment_days: int = 180
    tax_days: int = 160
    storage_days: int = 180
    customs_storage_profit: float = 0.0
    dividend_ratio: float = 0.3
    joint_venture_rate: float = 0.045
    entrusted_rate: float = 0.035
    joint_margin_ratio: float = 0.1
    entrusted_margin_ratio: float = 0.2
    supplier_advance_ratio: float = 0.6
    tax_rate: float = 0.2208
    unit_price: float = 50000.0
    quantity: float = 28.0
    storage_unit_cost: float = 2.1
    customs_fee: float = 5500.0
    other_fees: float = 0.0
    daily_interest_rate: float = 0.000164


@dataclass
class BreakEvenIntermediateResults:
    """中间计算结果"""

    total_value: float
    supplier_advance: float
    final_payment: float
    tax_amount: float
    storage_cost: float


@dataclass
class BreakEvenFundCostResults:
    """资金成本结果"""

    advance_fund_cost: float
    final_fund_cost: float
    tax_fund_cost: float
    total_fund_cost: float


@dataclass
class BreakEvenMarginResults:
    """保证金结果"""

    joint_margin: float
    entrusted_margin: float
    margin_income: float


@dataclass
class BreakEvenProfitResults:
    """盈亏分析结果"""

    operating_income: float
    entrusted_income: float
    total_income: float
    entrusted_fund_cost: float
    entrusted_profit: float


@dataclass
class BreakEvenCalculationResults:
    """盈亏平衡计算完整结果"""

    intermediate: BreakEvenIntermediateResults
    fund_cost: BreakEvenFundCostResults
    margin: BreakEvenMarginResults
    profit: BreakEvenProfitResults
    total_cost: float
    break_even_point: float
    profit_margin: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "intermediate": {
                "total_value": self.intermediate.total_value,
                "supplier_advance": self.intermediate.supplier_advance,
                "final_payment": self.intermediate.final_payment,
                "tax_amount": self.intermediate.tax_amount,
                "storage_cost": self.intermediate.storage_cost,
            },
            "fund_cost": {
                "advance_fund_cost": self.fund_cost.advance_fund_cost,
                "final_fund_cost": self.fund_cost.final_fund_cost,
                "tax_fund_cost": self.fund_cost.tax_fund_cost,
                "total_fund_cost": self.fund_cost.total_fund_cost,
            },
            "margin": {
                "joint_margin": self.margin.joint_margin,
                "entrusted_margin": self.margin.entrusted_margin,
                "margin_income": self.margin.margin_income,
            },
            "profit": {
                "operating_income": self.profit.operating_income,
                "entrusted_income": self.profit.entrusted_income,
                "total_income": self.profit.total_income,
                "entrusted_fund_cost": self.profit.entrusted_fund_cost,
                "entrusted_profit": self.profit.entrusted_profit,
            },
            "total_cost": self.total_cost,
            "break_even_point": self.break_even_point,
            "profit_margin": self.profit_margin,
        }


class BreakEvenCalculationService:
    """
    盈亏平衡计算领域服务

    封装所有盈亏平衡相关的计算逻辑。
    """

    def calculate(self, params: BreakEvenCalculationParams) -> BreakEvenCalculationResults:
        """
        执行盈亏平衡计算

        Args:
            params: 计算参数

        Returns:
            计算结果
        """
        # 1. 中间变量计算
        total_value = params.unit_price * params.quantity
        supplier_advance = total_value * params.supplier_advance_ratio
        final_payment = total_value * (1 - params.supplier_advance_ratio)
        tax_amount = total_value * params.tax_rate
        storage_cost = params.quantity * params.storage_days * params.storage_unit_cost

        intermediate = BreakEvenIntermediateResults(
            total_value=total_value,
            supplier_advance=supplier_advance,
            final_payment=final_payment,
            tax_amount=tax_amount,
            storage_cost=storage_cost,
        )

        # 2. 资金成本计算
        advance_fund_cost = supplier_advance * params.advance_payment_days * params.daily_interest_rate
        final_fund_cost = final_payment * params.final_payment_days * params.daily_interest_rate
        tax_fund_cost = tax_amount * params.tax_days * params.daily_interest_rate
        total_fund_cost = advance_fund_cost + final_fund_cost + tax_fund_cost

        fund_cost = BreakEvenFundCostResults(
            advance_fund_cost=advance_fund_cost,
            final_fund_cost=final_fund_cost,
            tax_fund_cost=tax_fund_cost,
            total_fund_cost=total_fund_cost,
        )

        # 3. 保证金计算
        joint_margin = total_value * params.joint_margin_ratio
        entrusted_margin = total_value * params.entrusted_margin_ratio
        margin_income = joint_margin * params.storage_days * params.daily_interest_rate

        margin = BreakEvenMarginResults(
            joint_margin=joint_margin,
            entrusted_margin=entrusted_margin,
            margin_income=margin_income,
        )

        # 4. 总成本计算
        total_cost = (
            total_value + total_fund_cost + storage_cost + params.customs_fee + params.other_fees - margin_income
        )

        # 5. 盈亏分析
        operating_income = (total_value + params.customs_storage_profit) * params.joint_venture_rate
        entrusted_income = total_value * params.entrusted_rate
        entrusted_fund_cost = entrusted_margin * params.storage_days * params.daily_interest_rate
        entrusted_profit = entrusted_income - entrusted_fund_cost

        profit = BreakEvenProfitResults(
            operating_income=operating_income,
            entrusted_income=entrusted_income,
            total_income=operating_income + entrusted_income,
            entrusted_fund_cost=entrusted_fund_cost,
            entrusted_profit=entrusted_profit,
        )

        # 6. 盈亏平衡点
        break_even_point = total_cost / params.unit_price if params.unit_price > 0 else 0
        profit_margin = profit.total_income / total_cost if total_cost > 0 else 0

        return BreakEvenCalculationResults(
            intermediate=intermediate,
            fund_cost=fund_cost,
            margin=margin,
            profit=profit,
            total_cost=total_cost,
            break_even_point=break_even_point,
            profit_margin=profit_margin,
        )
