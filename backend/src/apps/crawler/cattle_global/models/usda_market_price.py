"""USDA 市场价格 Pydantic DTO。

定义 USDA 市场价格相关的请求/响应模型。
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class USDAMarketPriceItem(BaseModel):
    """单条 USDA 市场价格记录。

    对应 usda_lmprs_prices 表中的一行，包含原始 $/cwt 价格和转换后的 元/kg 价格。
    """

    report_type: str = Field(..., description="报告类型，如 'Slaughter Steers'")
    report_begin_date: str = Field(..., description="报告起始日期，YYYY-MM-DD")
    report_end_date: str = Field(..., description="报告结束日期，YYYY-MM-DD")
    price_dollars_per_cwt: float = Field(..., description="美元/英担价格")
    price_yuan_per_kg: float = Field(..., description="人民币/公斤价格")


class USDAMarketPriceResponse(BaseModel):
    """USDA 市场价格查询响应。

    包含年份范围、价格数据列表和可用的报告类型。
    """

    year_range: dict[str, int] = Field(
        ...,
        description="年份范围，如 {'start': 2010, 'end': 2024}",
    )
    prices: list[USDAMarketPriceItem] = Field(
        default_factory=list,
        description="价格数据列表",
    )
    report_types: list[str] = Field(
        default_factory=list,
        description="可用的 report_type 列表",
    )
