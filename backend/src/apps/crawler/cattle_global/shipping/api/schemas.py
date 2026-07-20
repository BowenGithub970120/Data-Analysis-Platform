"""海运运价 API —— FastAPI 请求/响应 Schema。

定义 API 层的统一响应包装和业务 Schema。
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 统一 API 响应格式
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class ApiResponse(BaseModel):
    """统一 API 响应格式。

    所有海运运价端点必须使用此格式包裹返回值。

    Fields:
        success: 请求是否成功
        data: 响应数据
        error: 错误信息（仅 success=False 时有值）
    """

    success: bool = True
    data: Any | None = None
    error: str | None = None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Excel 上传响应
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class UploadResponseSchema(BaseModel):
    """Excel 上传响应 Schema。

    Fields:
        routes_created: 新建航线数
        records_inserted: 插入/更新的运价记录数
        scfis_inserted: 插入/更新的 SCFIS 期货记录数
        errors: 错误信息列表
    """

    routes_created: int = 0
    records_inserted: int = 0
    scfis_inserted: int = 0
    errors: list[str] = Field(default_factory=list)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SCFIS 期货
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class ScfisFuturesSchema(BaseModel):
    """SCFIS 欧线期货数据点 Schema。

    Fields:
        trade_date: 交易日期
        open: 开盘价
        high: 最高价
        low: 最低价
        close: 收盘价
        settle: 结算价（可为 null）
        volume: 成交量（手）
        open_interest: 持仓量（手）
        contract_type: 合约类型 (active/continuous)
    """

    trade_date: str = Field(description="交易日期 YYYY-MM-DD")
    open: float = Field(description="开盘价")
    high: float = Field(description="最高价")
    low: float = Field(description="最低价")
    close: float = Field(description="收盘价")
    settle: float | None = Field(default=None, description="结算价")
    volume: int = Field(default=0, description="成交量（手）")
    open_interest: int = Field(default=0, description="持仓量（手）")
    contract_type: str = Field(default="active", description="合约类型")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Section 数据
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class PricePointSchema(BaseModel):
    """价格数据点。"""

    date: str = Field(description="日期 YYYY-MM-DD")
    value: float = Field(description="价格值")
    prev_value: float | None = Field(default=None, description="前一期值（用于计算涨跌）")
    change_pct: float | None = Field(default=None, description="涨跌幅 %")


class PriceSeriesSchema(BaseModel):
    """价格序列。"""

    name: str = Field(description="指标名称")
    data: list[PricePointSchema] = Field(default_factory=list)
    unit: str = Field(default="", description="单位")
    source: str = Field(default="", description="数据来源（BDI/BDTI/CDFI/CICFI/SCFI/SPOT/FBX/TCI/FDI）")
    route_code: str = Field(default="", description="航线代码")


class ShippingSectionDataSchema(BaseModel):
    """Section 聚合数据 Schema。

    Fields:
        section_key: Section key
        series: 该 Section 下的所有运价序列
        scfis_futures: SCFIS 期货数据（仅 china-europe section 有）
        last_update: 最后更新时间
    """

    section_key: str = Field(description="Section key")
    series: list[PriceSeriesSchema] = Field(default_factory=list, description="运价序列列表")
    scfis_futures: list[ScfisFuturesSchema] | None = Field(
        default=None, description="SCFIS 期货数据（仅 china-europe）"
    )
    last_update: str | None = Field(default=None, description="最后更新时间 ISO 8601")
