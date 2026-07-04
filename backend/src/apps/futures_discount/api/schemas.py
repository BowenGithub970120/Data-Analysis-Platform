"""期货折价现货模型 - Pydantic 请求/响应模型"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _to_camel(snake: str) -> str:
    """snake_case → camelCase"""
    parts = snake.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


class CalculationParamsRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, alias_generator=_to_camel)

    # 数据筛选
    futures_data_sources: list[str] = Field(
        default_factory=list, alias="futuresDataSources", description="期货数据来源"
    )
    futures_origin: str = Field(default="", alias="futuresOrigin", description="期货产地")
    futures_part: str = Field(default="", alias="futuresPart", description="期货部位")
    futures_percentile: float = Field(
        default=50.0, ge=0.0, le=100.0, alias="futuresPercentile", description="期货取价百分位"
    )
    spot_data_sources: list[str] = Field(default_factory=list, alias="spotDataSources", description="现货数据来源")
    spot_origin: str = Field(default="", alias="spotOrigin", description="现货产地")
    spot_part: str = Field(default="", alias="spotPart", description="现货部位")
    spot_factory_code: str = Field(
        default="", alias="spotFactoryCode", description="现货厂号（按 2026-07-03 用户要求新增）"
    )
    spot_percentile: float = Field(default=50.0, ge=0.0, le=100.0, alias="spotPercentile", description="现货取价百分位")

    # 税率参数
    tariff_rate: float = Field(default=12.0, ge=0.0, le=100.0, alias="tariffRate", description="关税税率(%)")
    vat_rate: float = Field(default=9.0, ge=0.0, le=100.0, alias="vatRate", description="增值税税率(%)")
    annual_funding_cost_rate: float = Field(
        default=5.0, ge=0.0, le=50.0, alias="annualFundingCostRate", description="年化资金成本率(%)"
    )
    first_payment_ratio: float = Field(
        default=30.0, ge=0.0, le=100.0, alias="firstPaymentRatio", description="第一次付款比例(%)"
    )
    first_payment_days: int = Field(
        default=30, ge=1, le=365, alias="firstPaymentDays", description="第一次资金占用天数"
    )
    second_payment_ratio: float = Field(
        default=60.0, ge=0.0, le=100.0, alias="secondPaymentRatio", description="第二次付款比例(%)"
    )
    second_payment_days: int = Field(
        default=60, ge=1, le=365, alias="secondPaymentDays", description="第二次资金占用天数"
    )
    final_payment_ratio: float = Field(
        default=10.0, ge=0.0, le=100.0, alias="finalPaymentRatio", description="尾款付款比例(%)"
    )
    final_payment_days: int = Field(default=90, ge=1, le=365, alias="finalPaymentDays", description="尾款资金占用天数")
    misc_fees: float = Field(default=0.0, ge=0.0, alias="miscFees", description="各项费用（元/吨）")

    @model_validator(mode="after")
    def check_ratio_sum(self):
        total = self.first_payment_ratio + self.second_payment_ratio + self.final_payment_ratio
        if abs(total - 100.0) > 0.001:
            raise ValueError(f"付款比例之和必须等于100%，当前为{total}%")
        return self


class CalculateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, alias_generator=_to_camel)

    start_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", alias="startDate", description="开始日期")
    end_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", alias="endDate", description="结束日期")
    params: CalculationParamsRequest


class SpotConvertedPointResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, alias_generator=_to_camel)

    date: str
    futures_price: float = Field(alias="futuresPrice")
    spot_price: float = Field(alias="spotPrice")
    exchange_rate: float = Field(alias="exchangeRate")
    converted_price: float = Field(alias="convertedPrice")
    spread: float
    spread_rate: float = Field(alias="spreadRate")


class CalculateResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, alias_generator=_to_camel)

    points: list[SpotConvertedPointResponse] = []
    avg_spread: float = Field(default=0.0, alias="avgSpread")
    avg_spread_rate: float = Field(default=0.0, alias="avgSpreadRate")


class FilterOptionsResponse(BaseModel):
    """产地/部位筛选选项"""

    origins: list[str] = []
    parts: list[str] = []
