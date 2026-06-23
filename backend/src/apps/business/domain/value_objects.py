"""经营分析上下文 - 值对象"""

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Money:
    """
    货币值对象

    表示金额和币种的组合。
    """

    amount: float
    currency: str = "CNY"

    def __add__(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError(f"Cannot add {self.currency} and {other.currency}")
        return Money(self.amount + other.amount, self.currency)

    def __mul__(self, multiplier: float) -> "Money":
        return Money(self.amount * multiplier, self.currency)

    def to_dict(self) -> dict[str, Any]:
        return {"amount": self.amount, "currency": self.currency}


@dataclass(frozen=True)
class DateRange:
    """
    日期范围值对象
    """

    start_date: date
    end_date: date

    def __post_init__(self) -> None:
        if self.start_date > self.end_date:
            raise ValueError("Start date must be before end date")

    @property
    def days(self) -> int:
        return (self.end_date - self.start_date).days

    def to_dict(self) -> dict[str, Any]:
        return {
            "startDate": self.start_date.isoformat(),
            "endDate": self.end_date.isoformat(),
            "days": self.days,
        }


@dataclass(frozen=True)
class PurchaseCost:
    """
    采购成本值对象

    Attributes:
        unit_price: 采购单价
        quantity: 采购数量
        tariff_rate: 关税税率
        vat_rate: 增值税税率
        freight: 运费
    """

    unit_price: float
    quantity: float
    tariff_rate: float = 0.0
    vat_rate: float = 0.0
    freight: float = 0.0

    @property
    def total_value(self) -> float:
        return self.unit_price * self.quantity

    @property
    def tariff(self) -> float:
        return self.total_value * self.tariff_rate

    @property
    def vat(self) -> float:
        return (self.total_value + self.tariff) * self.vat_rate

    @property
    def total_cost(self) -> float:
        return self.total_value + self.tariff + self.vat + self.freight

    def to_dict(self) -> dict[str, Any]:
        return {
            "unitPrice": self.unit_price,
            "quantity": self.quantity,
            "tariffRate": self.tariff_rate,
            "vatRate": self.vat_rate,
            "freight": self.freight,
            "totalValue": self.total_value,
            "tariff": self.tariff,
            "vat": self.vat,
            "totalCost": self.total_cost,
        }


@dataclass(frozen=True)
class SalesInfo:
    """
    销售信息值对象
    """

    unit_price: float
    quantity: float
    exchange_rate: float = 1.0

    @property
    def total_revenue(self) -> float:
        return self.unit_price * self.quantity * self.exchange_rate

    def to_dict(self) -> dict[str, Any]:
        return {
            "unitPrice": self.unit_price,
            "quantity": self.quantity,
            "exchangeRate": self.exchange_rate,
            "totalRevenue": self.total_revenue,
        }
