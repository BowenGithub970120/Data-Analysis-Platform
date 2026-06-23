"""回测交易上下文 - API Schemas"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class BacktestCreate(BaseModel):
    """创建回测请求"""

    strategy_id: int = Field(..., description="策略ID")
    name: str = Field(..., min_length=1, max_length=100, description="回测名称")
    start_date: str = Field(..., description="开始日期 YYYY-MM-DD")
    end_date: str = Field(..., description="结束日期 YYYY-MM-DD")
    initial_capital: float = Field(default=1000000.0, description="初始资金")
    commission: float = Field(default=0.0003, description="佣金费率")


class BacktestResponse(BaseModel):
    """回测响应"""

    id: int
    strategy_id: int
    name: str
    start_date: str
    end_date: str
    initial_capital: float
    commission: float
    status: str
    final_value: float = 0.0
    total_return: float = 0.0
    annual_return: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0
    win_rate: float = 0.0
    total_trades: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BacktestListResponse(BaseModel):
    """回测列表响应"""

    items: list[BacktestResponse]
    total: int
    page: int
    page_size: int


class BacktestResultResponse(BaseModel):
    """回测结果响应"""

    backtest_id: int
    summary: dict[str, Any]
    equity_curve: list[dict[str, Any]] = Field(default_factory=list)
    drawdown_curve: list[dict[str, Any]] = Field(default_factory=list)
    trades: list[dict[str, Any]] = Field(default_factory=list)
    indicators: dict[str, list] = Field(default_factory=dict)


class BacktestTradeResponse(BaseModel):
    """回测交易记录响应"""

    id: int
    stock_code: str
    side: str
    price: float
    quantity: int
    amount: float
    pnl: float = 0.0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
