"""
Break-Even Pydantic Models
==========================
Request/Response schemas for Break-Even Analysis API.

层级：Model 层（Pydantic schemas）
"""

from __future__ import annotations

from pydantic import BaseModel, Field

# ── 计算参数 Schemas ──────────────────────────────────────────────────────────


class CalculationParams(BaseModel):
    """计算参数"""

    advance_payment_days: int = Field(default=270, description="预付款天数")
    final_payment_days: int = Field(default=180, description="尾款天数")
    tax_days: int = Field(default=160, description="税金天数")
    storage_days: int = Field(default=180, description="仓储天数")
    customs_storage_profit: float = Field(default=0, description="清关仓储利润")
    dividend_ratio: float = Field(default=0.3, description="分红比例")
    joint_venture_rate: float = Field(default=0.045, description="联营费率")
    entrusted_rate: float = Field(default=0.035, description="委托业务考核费率")
    joint_margin_ratio: float = Field(default=0.1, description="联营保证金比例")
    entrusted_margin_ratio: float = Field(default=0.2, description="委托保证金比例")
    supplier_advance_ratio: float = Field(default=0.6, description="供应商预付比例")
    tax_rate: float = Field(default=0.2208, description="关税增值税比例")
    unit_price: float = Field(default=50000, description="货物单价")
    quantity: float = Field(default=28, description="货物数量")
    storage_unit_cost: float = Field(default=2.1, description="仓储成本单价")
    customs_fee: float = Field(default=5500, description="清关费用")
    other_fees: float = Field(default=0, description="其他费用")
    daily_interest_rate: float = Field(default=0.000164, description="资金日利率")


# ── 计算结果 Schemas ──────────────────────────────────────────────────────────


class IntermediateResults(BaseModel):
    """中间计算结果"""

    total_value: float = Field(description="总货值")
    supplier_advance: float = Field(description="供应商预付款")
    final_payment: float = Field(description="尾款金额")
    tax_amount: float = Field(description="关税增值税")
    storage_cost: float = Field(description="仓储成本")


class FundCostResults(BaseModel):
    """资金成本结果"""

    advance_fund_cost: float = Field(description="预付款资金成本")
    final_fund_cost: float = Field(description="尾款资金成本")
    tax_fund_cost: float = Field(description="税金资金成本")
    total_fund_cost: float = Field(description="总资金成本")


class MarginResults(BaseModel):
    """保证金结果"""

    joint_margin: float = Field(description="联营保证金")
    margin_income: float = Field(description="保证金收入")


class ProfitAnalysisResults(BaseModel):
    """盈亏分析结果"""

    break_even_rate: float = Field(description="最低涨幅(%)")
    operating_income: float = Field(description="营业收入")
    company_profit: float = Field(description="公司利润")
    partner_profit: float = Field(description="合作方利润")
    net_profit: float = Field(description="净利润")


class EntrustedResults(BaseModel):
    """委托业务结果"""

    entrusted_income: float = Field(description="委托业务营业收入")
    entrusted_margin: float = Field(description="委托业务保证金")
    entrusted_margin_income: float = Field(description="委托业务保证金收入")


class CalculationResults(BaseModel):
    """完整计算结果"""

    intermediate: IntermediateResults
    fund_cost: FundCostResults
    margin: MarginResults
    total_cost: float = Field(description="总成本")
    profit_analysis: ProfitAnalysisResults
    entrusted: EntrustedResults


# ── CRUD Schemas ─────────────────────────────────────────────────────────────


class ScenarioCreate(BaseModel):
    """创建方案请求"""

    name: str = Field(..., description="方案名称")
    description: str | None = Field(default=None, description="方案描述")
    advance_payment_days: int = Field(default=270)
    final_payment_days: int = Field(default=180)
    tax_days: int = Field(default=160)
    storage_days: int = Field(default=180)
    customs_storage_profit: float = Field(default=0)
    dividend_ratio: float = Field(default=0.3)
    joint_venture_rate: float = Field(default=0.045)
    entrusted_rate: float = Field(default=0.035)
    joint_margin_ratio: float = Field(default=0.1)
    entrusted_margin_ratio: float = Field(default=0.2)
    supplier_advance_ratio: float = Field(default=0.6)
    tax_rate: float = Field(default=0.2208)
    unit_price: float = Field(default=50000)
    quantity: float = Field(default=28)
    storage_unit_cost: float = Field(default=2.1)
    customs_fee: float = Field(default=5500)
    other_fees: float = Field(default=0)
    daily_interest_rate: float = Field(default=0.000164)


class ScenarioUpdate(BaseModel):
    """更新方案请求"""

    name: str | None = None
    description: str | None = None
    advance_payment_days: int | None = None
    final_payment_days: int | None = None
    tax_days: int | None = None
    storage_days: int | None = None
    customs_storage_profit: float | None = None
    dividend_ratio: float | None = None
    joint_venture_rate: float | None = None
    entrusted_rate: float | None = None
    joint_margin_ratio: float | None = None
    entrusted_margin_ratio: float | None = None
    supplier_advance_ratio: float | None = None
    tax_rate: float | None = None
    unit_price: float | None = None
    quantity: float | None = None
    storage_unit_cost: float | None = None
    customs_fee: float | None = None
    other_fees: float | None = None
    daily_interest_rate: float | None = None


class ScenarioResponse(BaseModel):
    """方案响应"""

    id: str
    name: str
    description: str | None
    user_id: str
    advance_payment_days: int
    final_payment_days: int
    tax_days: int
    storage_days: int
    customs_storage_profit: float
    dividend_ratio: float
    joint_venture_rate: float
    entrusted_rate: float
    joint_margin_ratio: float
    entrusted_margin_ratio: float
    supplier_advance_ratio: float
    tax_rate: float
    unit_price: float
    quantity: float
    storage_unit_cost: float
    customs_fee: float
    other_fees: float
    daily_interest_rate: float
    calculated_results: dict | None = None
    created_at: str
    updated_at: str
