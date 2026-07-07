"""策略研究上下文 - API Schemas"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StrategyBase(BaseModel):
    """策略基础Schema"""

    name: str = Field(..., min_length=1, max_length=100, description="策略名称")
    code: str = Field(..., description="策略代码")
    strategy_type: str = Field(..., description="策略类型")
    market_type: str = Field(default="stock", description="市场类型")
    parameters: dict[str, Any] | None = Field(default=None, description="策略参数")


class StrategyCreate(StrategyBase):
    """创建策略请求"""

    pass


class StrategyUpdate(BaseModel):
    """更新策略请求"""

    name: str | None = Field(None, min_length=1, max_length=100)
    code: str | None = None
    parameters: dict[str, Any] | None = None


class StrategyPromote(BaseModel):
    """策略状态推进请求"""

    target_status: str = Field(..., description="目标状态: paper/live_ready/active/paused/archived/draft")


class StrategyResponse(StrategyBase):
    """策略响应"""

    id: int
    status: str
    created_at: datetime
    updated_at: datetime
    created_by: int | None = None

    model_config = ConfigDict(from_attributes=True)


class StrategyListResponse(BaseModel):
    """策略列表响应"""

    items: list[StrategyResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class StrategySignalResponse(BaseModel):
    """策略信号响应"""

    id: int
    strategy_id: int
    stock_code: str
    signal_type: str
    strength: float
    price: float
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class BacktestRequest(BaseModel):
    """回测请求"""

    strategy_id: int = Field(..., description="策略ID")
    start_date: str = Field(..., description="开始日期 YYYY-MM-DD")
    end_date: str = Field(..., description="结束日期 YYYY-MM-DD")
    initial_capital: float = Field(default=1000000.0, description="初始资金")
    commission_rate: float = Field(default=0.0003, description="佣金费率")


class BacktestResponse(BaseModel):
    """回测响应"""

    id: int
    strategy_id: int
    start_date: str
    end_date: str
    initial_capital: float
    final_value: float
    total_return: float
    annual_return: float
    sharpe_ratio: float
    max_drawdown: float
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
