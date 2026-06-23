"""市场数据上下文 - 值对象"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class Price:
    """
    价格值对象

    封装价格，确保非负和精度。
    """

    value: Decimal

    def __post_init__(self):
        try:
            if isinstance(self.value, int | float | str):
                object.__setattr__(self, "value", Decimal(str(self.value)))
        except (InvalidOperation, TypeError):
            raise ValueError(f"无效的价格值: {self.value}") from None  # noqa: B904
        if self.value < 0:
            raise ValueError("价格不能为负数") from None  # noqa: B904

    def __str__(self) -> str:
        return f"¥{self.value:.2f}"

    def __repr__(self) -> str:
        return f"Price({self.value!r})"

    def __eq__(self, other) -> bool:
        if isinstance(other, Price):
            return self.value == other.value
        return NotImplemented

    def __lt__(self, other) -> bool:
        if isinstance(other, Price):
            return self.value < other.value
        return NotImplemented

    def __le__(self, other) -> bool:
        return self == other or self < other

    def __gt__(self, other) -> bool:
        if isinstance(other, Price):
            return self.value > other.value
        return NotImplemented

    def __ge__(self, other) -> bool:
        return self == other or self > other

    def __add__(self, other) -> "Price":
        if isinstance(other, Price):
            return Price(self.value + other.value)
        return NotImplemented

    def __sub__(self, other) -> "Price":
        if isinstance(other, Price):
            return Price(self.value - other.value)
        return NotImplemented

    def __mul__(self, other) -> "Price":
        if isinstance(other, int | float):
            return Price(self.value * Decimal(str(other)))
        return NotImplemented

    def to_float(self) -> float:
        return float(self.value)

    @classmethod
    def from_float(cls, value: float) -> "Price":
        return cls(Decimal(str(value)))


@dataclass(frozen=True)
class Volume:
    """
    成交量值对象

    封装成交量，确保非负。
    """

    value: int

    def __post_init__(self):
        if not isinstance(self.value, int):
            raise ValueError(f"成交量必须是整数: {self.value}") from None  # noqa: B904
        if self.value < 0:
            raise ValueError("成交量不能为负数") from None  # noqa: B904

    def __str__(self) -> str:
        if self.value >= 100000000:
            return f"{self.value / 100000000:.2f}亿股"
        elif self.value >= 10000:
            return f"{self.value / 10000:.2f}万股"
        return f"{self.value}股"

    def __repr__(self) -> str:
        return f"Volume({self.value!r})"

    def __eq__(self, other) -> bool:
        if isinstance(other, Volume):
            return self.value == other.value
        return NotImplemented

    def __lt__(self, other) -> bool:
        if isinstance(other, Volume):
            return self.value < other.value
        return NotImplemented

    def to_int(self) -> int:
        return self.value

    @classmethod
    def from_int(cls, value: int) -> "Volume":
        return cls(value)


@dataclass(frozen=True)
class MarketDataQuery:
    """
    市场数据查询参数值对象

    封装查询参数，验证有效性。
    """

    symbol: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    limit: int = 100
    offset: int = 0

    def __post_init__(self):
        if self.limit <= 0:
            raise ValueError("limit 必须大于0") from None  # noqa: B904
        if self.offset < 0:
            raise ValueError("offset 不能为负数") from None  # noqa: B904
        if self.limit > 10000:
            raise ValueError("limit 不能超过10000") from None  # noqa: B904
