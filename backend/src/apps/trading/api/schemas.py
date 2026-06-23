"""交易上下文 - API schemas"""

from datetime import datetime

from pydantic import BaseModel, Field


class OrderCreate(BaseModel):
    """创建订单请求"""

    symbol: str = Field(..., description="标的代码")
    side: str = Field(..., description="买卖方向: buy/sell")
    order_type: str = Field(default="market", description="订单类型: market/limit/stop")
    quantity: int = Field(..., description="数量")
    price: float = Field(default=0, description="价格")


class OrderResponse(BaseModel):
    """订单响应"""

    id: int | None = None
    symbol: str
    side: str
    order_type: str
    price: float
    quantity: int
    filled_quantity: int
    remaining_quantity: int
    status: str
    is_completed: bool
    created_at: datetime
    updated_at: datetime


class PositionResponse(BaseModel):
    """持仓响应"""

    symbol: str
    quantity: int
    avg_cost: float
    current_price: float
    market_value: float
    unrealized_pnl: float
    unrealized_pnl_rate: float
