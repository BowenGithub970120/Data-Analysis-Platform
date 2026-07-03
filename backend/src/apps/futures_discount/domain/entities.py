"""期货折价现货模型 - 领域实体"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CalculationParams:
    """计算参数"""

    # 数据筛选
    futures_data_sources: list[str] = field(default_factory=list)  # 期货数据来源
    futures_origin: str = ""  # 期货产地
    futures_part: str = ""  # 期货部位
    futures_percentile: float = 50.0  # 期货取价百分位 (默认中位数)
    spot_data_sources: list[str] = field(default_factory=list)  # 现货数据来源
    spot_origin: str = ""  # 现货产地
    spot_part: str = ""  # 现货部位
    spot_factory_code: str = ""  # 现货厂号（按 2026-07-03 用户要求新增；空表示全部）
    spot_percentile: float = 50.0  # 现货取价百分位 (默认中位数)

    # 税率参数
    tariff_rate: float = 12.0  # 关税税率 (百分比，如12表示12%)
    vat_rate: float = 9.0  # 增值税税率
    annual_funding_cost_rate: float = 5.0  # 年化资金成本率

    # 付款节点
    first_payment_ratio: float = 30.0  # 第一次付款比例
    first_payment_days: int = 30  # 第一次资金占用天数
    second_payment_ratio: float = 60.0  # 第二次付款比例
    second_payment_days: int = 60  # 第二次资金占用天数
    final_payment_ratio: float = 10.0  # 尾款付款比例
    final_payment_days: int = 90  # 尾款资金占用天数

    misc_fees: float = 0.0  # 各项费用（元/吨）

    @property
    def payment_ratio_sum(self) -> float:
        return self.first_payment_ratio + self.second_payment_ratio + self.final_payment_ratio

    @property
    def is_payment_ratio_valid(self) -> bool:
        return abs(self.payment_ratio_sum - 100.0) < 0.001

    @property
    def funding_cost(self) -> float:
        """计算资金成本系数（百分比形式，使用时需乘以期货价*汇率）"""
        rate = self.annual_funding_cost_rate / 100.0
        weighted_days = (
            (self.first_payment_ratio / 100.0) * (self.first_payment_days / 360.0)
            + (self.second_payment_ratio / 100.0) * (self.second_payment_days / 360.0)
            + (self.final_payment_ratio / 100.0) * (self.final_payment_days / 360.0)
        )
        return rate * weighted_days


@dataclass
class SpotConvertedPoint:
    """现货折算价数据点"""

    date: str
    futures_price: float  # 期货取价（指定百分位）
    spot_price: float  # 现货取价（指定百分位）
    exchange_rate: float  # 当日汇率
    converted_price: float  # 现货折算价
    spread: float  # 价差 = 现货价 - 折算价
    spread_rate: float  # 价差率 = 价差 / 折算价 * 100%


@dataclass
class FuturesDiscountResult:
    """计算结果"""

    points: list[SpotConvertedPoint] = field(default_factory=list)
    avg_spread: float = 0.0
    avg_spread_rate: float = 0.0
