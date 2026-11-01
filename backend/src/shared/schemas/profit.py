"""
Profit Pydantic Models
=====================
Request/Response schemas for Profit Analysis API.

层级：Model 层（Pydantic schemas）
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class BusinessCreate(BaseModel):
    """创建业务记录请求"""

    user_id: str | None = None
    userId: str | None = None
    user_email: str | None = None
    userEmail: str | None = None
    user_name: str | None = None
    userName: str | None = None
    business_data: dict | None = None
    businessData: dict | None = None
    role_code: str | None = None


class BusinessUpdate(BaseModel):
    """更新业务记录请求"""

    business_data: dict | None = None
    businessData: dict | None = None
    user_id: str | None = None
    userId: str | None = None
    role_code: str | None = None


class BusinessRecord(BaseModel):
    """业务记录响应"""

    id: int
    userId: str
    userEmail: str
    userName: str
    createTime: str
    updateTime: str
    businessData: dict


class DraftSave(BaseModel):
    """保存草稿请求"""

    user_id: str | None = None
    userId: str | None = None
    user_email: str | None = None
    userEmail: str | None = None
    draft_data: dict | None = None
    draftData: dict | None = None
    form_data: dict | None = None
    formData: dict | None = None
    current_step: int | None = 0
    currentStep: int | None = None


class DraftResponse(BaseModel):
    """草稿响应"""

    id: int
    userId: str
    userEmail: str
    formData: dict
    draftData: dict
    currentStep: int
    createTime: str
    updateTime: str


# ── Performance 分析请求模型 ─────────────────────────────────────────────────


class EquityPoint(BaseModel):
    """资金曲线数据点"""

    date: str
    value: float


class TradeRecord(BaseModel):
    """交易记录"""

    date: str
    side: str  # 'buy' | 'sell'
    price: float
    volume: float
    amount: float | None = None
    commission: float | None = None
    pnl: float | None = None
    pnl_rate: float | None = None


class PerformanceRequest(BaseModel):
    """绩效报告请求"""

    equity_curve: list[EquityPoint]
    initial_capital: float = 100000
    trades: list[TradeRecord] | None = None
    benchmark_equity: list[EquityPoint] | None = None
    risk_free: float = 0.0
    rolling_window: int = 63
    backtest_id: str | None = None


class RollingMetricsRequest(BaseModel):
    """滚动指标请求"""

    equity_curve: list[EquityPoint]
    initial_capital: float = 100000
    benchmark_equity: list[EquityPoint] | None = None
    window: int = 63


class BacktestCompareRequest(BaseModel):
    """多回测对比请求（绩效分析页「多回测对比」面板）"""

    backtest_ids: list[str] = Field(..., min_length=1, max_length=20, description="回测记录 ID 列表，最多 20 个")


class FactorExposureRequest(BaseModel):
    """因子暴露请求"""

    equity_curve: list[EquityPoint]
    initial_capital: float = 100000
    rolling_window: int = 63


class AdvancedAttributionRequest(BaseModel):
    """高级归因请求"""

    equity_curve: list[EquityPoint]
    initial_capital: float = 100000
    trades: list[TradeRecord] | None = None
    benchmark_equity: list[EquityPoint] | None = None
