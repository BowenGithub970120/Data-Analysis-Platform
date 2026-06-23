"""市场数据上下文 - API schemas"""

from datetime import date, datetime

from pydantic import BaseModel, Field


class MarketDataCreate(BaseModel):
    """创建市场数据请求"""

    symbol: str = Field(..., description="标的代码")
    asset_type: str = Field(default="stock", description="资产类型")
    trade_date: date = Field(..., description="交易日期")
    open: float = Field(..., description="开盘价")
    high: float = Field(..., description="最高价")
    low: float = Field(..., description="最低价")
    close: float = Field(..., description="收盘价")
    volume: float = Field(default=0, description="成交量")
    amount: float = Field(default=0, description="成交额")
    data_source: str = Field(default="mock", description="数据来源")


class MarketDataResponse(BaseModel):
    """市场数据响应"""

    id: int | None = None
    symbol: str
    asset_type: str
    trade_date: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float
    change: float
    change_rate: float
    is_up: bool
    data_source: str
    created_at: datetime


class SymbolCreate(BaseModel):
    """创建标的请求"""

    symbol: str = Field(..., description="标的代码")
    name: str = Field(..., description="标的名称")
    asset_type: str = Field(default="stock", description="资产类型")
    exchange: str = Field(..., description="交易所")
    list_date: date | None = Field(None, description="上市日期")
    delist_date: date | None = Field(None, description="退市日期")


class SymbolResponse(BaseModel):
    """标的响应"""

    symbol: str
    name: str
    asset_type: str
    exchange: str
    list_date: date | None = None
    delist_date: date | None = None
    is_active: bool


class LatestPriceResponse(BaseModel):
    """最新价格响应"""

    symbol: str
    price: float | None = None
