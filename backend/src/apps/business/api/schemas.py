"""经营分析上下文 - API Schemas"""

from typing import Any

from pydantic import BaseModel, Field

# ── 业务记录 Schemas ──────────────────────────────────────────────────────────


class BusinessRecordCreate(BaseModel):
    """创建业务记录请求"""

    user_id: str | None = None
    userId: str | None = None
    user_email: str | None = None
    userEmail: str | None = None
    user_name: str | None = None
    userName: str | None = None
    business_data: dict[str, Any] | None = None
    businessData: dict[str, Any] | None = None


class BusinessRecordUpdate(BaseModel):
    """更新业务记录请求"""

    business_data: dict[str, Any] | None = None
    businessData: dict[str, Any] | None = None


class BusinessRecordResponse(BaseModel):
    """业务记录响应"""

    id: int
    userId: str
    userEmail: str
    userName: str
    businessData: dict[str, Any]
    createTime: str
    updateTime: str


class BusinessRecordListResponse(BaseModel):
    """业务记录列表响应"""

    records: list[BusinessRecordResponse]
    total: int
    success: bool = True


# ── 草稿 Schemas ──────────────────────────────────────────────────────────────


class DraftSave(BaseModel):
    """保存草稿请求"""

    user_id: str | None = None
    userId: str | None = None
    user_email: str | None = None
    userEmail: str | None = None
    draft_data: dict[str, Any] | None = None
    draftData: dict[str, Any] | None = None
    form_data: dict[str, Any] | None = None
    formData: dict[str, Any] | None = None
    current_step: int = 0


class DraftResponse(BaseModel):
    """草稿响应"""

    userId: str
    email: str
    draftData: dict[str, Any]
    currentStep: int
    updateTime: str | None = None


# ── 盈亏平衡 Schemas ──────────────────────────────────────────────────────────


class BreakEvenCalculationParams(BaseModel):
    """盈亏平衡计算参数"""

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


class BreakEvenCalculationResults(BaseModel):
    """盈亏平衡计算结果"""

    intermediate: dict[str, float]
    fund_cost: dict[str, float]
    margin: dict[str, float]
    profit: dict[str, float]
    total_cost: float
    break_even_point: float
    profit_margin: float


class BreakEvenScenarioCreate(BaseModel):
    """创建盈亏平衡方案"""

    name: str = Field(default="", description="方案名称")
    params: dict[str, Any] = Field(default_factory=dict, description="计算参数")


class BreakEvenScenarioUpdate(BaseModel):
    """更新盈亏平衡方案"""

    name: str | None = None
    params: dict[str, Any] | None = None
    results: dict[str, Any] | None = None


class BreakEvenScenarioResponse(BaseModel):
    """盈亏平衡方案响应"""

    id: str
    userId: str
    name: str
    params: dict[str, Any]
    results: dict[str, Any]
    createdAt: str
    updatedAt: str
