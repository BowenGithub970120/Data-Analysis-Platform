"""交易上下文 - 值对象"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class PriceLevel:
    """
    价格水平值对象

    封装价格，确保大于0（交易价格必须为正）。
    """

    value: Decimal

    def __post_init__(self):
        try:
            if isinstance(self.value, int | float | str):
                object.__setattr__(self, "value", Decimal(str(self.value)))
        except (InvalidOperation, TypeError):
            raise ValueError(f"无效的价格水平值: {self.value}") from None  # noqa: B904
        if self.value <= 0:
            raise ValueError("价格必须大于0") from None  # noqa: B904

    def __str__(self) -> str:
        return f"¥{self.value:.2f}"

    def __repr__(self) -> str:
        return f"PriceLevel({self.value!r})"

    def __eq__(self, other) -> bool:
        if isinstance(other, PriceLevel):
            return self.value == other.value
        return NotImplemented

    def __lt__(self, other) -> bool:
        if isinstance(other, PriceLevel):
            return self.value < other.value
        return NotImplemented

    def __le__(self, other) -> bool:
        return self == other or self < other

    def __gt__(self, other) -> bool:
        if isinstance(other, PriceLevel):
            return self.value > other.value
        return NotImplemented

    def __ge__(self, other) -> bool:
        return self == other or self > other

    def __add__(self, other) -> "PriceLevel":
        if isinstance(other, PriceLevel):
            return PriceLevel(self.value + other.value)
        return NotImplemented

    def __sub__(self, other) -> "PriceLevel":
        if isinstance(other, PriceLevel):
            return PriceLevel(self.value - other.value)
        return NotImplemented

    def to_float(self) -> float:
        return float(self.value)

    @classmethod
    def from_float(cls, value: float) -> "PriceLevel":
        return cls(Decimal(str(value)))


@dataclass(frozen=True)
class Quantity:
    """
    交易数量值对象

    封装交易数量，确保为正整数。
    """

    value: int

    def __post_init__(self):
        if not isinstance(self.value, int):
            raise ValueError(f"交易数量必须是整数: {self.value}") from None  # noqa: B904
        if self.value <= 0:
            raise ValueError("交易数量必须为正整数") from None  # noqa: B904

    def __str__(self) -> str:
        return f"{self.value}股"

    def __repr__(self) -> str:
        return f"Quantity({self.value!r})"

    def __eq__(self, other) -> bool:
        if isinstance(other, Quantity):
            return self.value == other.value
        return NotImplemented

    def __lt__(self, other) -> bool:
        if isinstance(other, Quantity):
            return self.value < other.value
        return NotImplemented

    def to_int(self) -> int:
        return self.value

    @classmethod
    def from_int(cls, value: int) -> "Quantity":
        return cls(value)


@dataclass(frozen=True)
class ExecutionConfig:
    """
    执行配置值对象

    封装订单执行相关配置。
    """

    slippage: float = 0.001  # 滑点（0-1）
    commission_rate: float = 0.0003  # 佣金费率
    min_commission: float = 5.0  # 最低佣金
    allow_partial: bool = True  # 是否允许部分成交

    def __post_init__(self):
        if not 0 <= self.slippage <= 1:
            raise ValueError("滑点必须在0-1之间") from None  # noqa: B904
        if not 0 <= self.commission_rate <= 1:
            raise ValueError("佣金费率必须在0-1之间") from None  # noqa: B904
        if self.min_commission < 0:
            raise ValueError("最低佣金不能为负数") from None  # noqa: B904

    def effective_commission(self, amount: float) -> float:
        """计算实际佣金"""
        return max(amount * self.commission_rate, self.min_commission)

    def apply_slippage(self, price: float, side: str) -> float:
        """应用滑点"""
        if side.upper() == "BUY":
            return price * (1 + self.slippage)
        else:
            return price * (1 - self.slippage)
