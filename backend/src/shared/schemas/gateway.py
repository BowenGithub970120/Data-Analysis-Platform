"""
Gateway 业务域 Pydantic 模型
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

__all__ = [
    "GatewayConnectRequest",
    "GatewayHealthInfo",
    "GatewayListResponse",
    "OrderRequest",
    "StopOrderRequest",
]


class GatewayConnectRequest(BaseModel):
    """连接 Gateway 请求体。"""

    exchange_type: str = Field(..., description="QMT | XTQUANT | CTP | IB_WEB | BINANCE | OKX")
    credentials: dict[str, Any] = Field(default_factory=dict)


class GatewayHealthInfo(BaseModel):
    """Gateway 健康状态响应。"""

    gateway_key: str
    strategy_name: str
    exchange: str
    asset_type: str
    account_id: str
    state: str
    is_healthy: bool
    market_connection: str
    trade_connection: str
    uptime_sec: float = 0
    strategy_count: int = 0
    symbol_count: int = 0
    tick_count: int = 0
    order_count: int = 0
    heartbeat_age_sec: float | None = None
    ref_count: int = 0
    instances: list[str] = Field(default_factory=list)
    recent_errors: list[dict] = Field(default_factory=list)


class GatewayListResponse(BaseModel):
    """Gateway 列表响应。"""

    gateways: list[GatewayHealthInfo]


class OrderRequest(BaseModel):
    """下单请求。"""

    symbol: str
    volume: int = Field(..., gt=0)
    side: str = Field(..., pattern="^(buy|sell)$")
    price: float = Field(0.0, ge=0)
    order_type: str = Field("MARKET")


class StopOrderRequest(BaseModel):
    """条件单（止损/止盈）请求。"""

    symbol: str
    trigger_price: float = Field(..., gt=0)
    volume: int = Field(..., gt=0)
    remark: str = Field(default="")
