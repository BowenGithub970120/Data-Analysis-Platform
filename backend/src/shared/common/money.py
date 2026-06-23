"""金额值对象"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class Money:
    """
    金额值对象

    使用 Decimal 确保精度，适用于金融计算。
    支持人民币(CNY)和美元(USD)。

    Example:
        >>> m1 = Money(1000.50)
        >>> m2 = Money(500.25)
        >>> print(m1 + m2)
        1500.75 CNY
        >>> print(m1 * 0.5)
        500.25 CNY
    """

    amount: Decimal
    currency: str = "CNY"  # CNY, USD

    def __post_init__(self):
        # 转换为 Decimal 并保留2位小数
        if isinstance(self.amount, int | float | str):
            object.__setattr__(
                self, "amount", Decimal(str(self.amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            )

    def __str__(self) -> str:
        return f"{self.amount} {self.currency}"

    def __repr__(self) -> str:
        return f"Money({self.amount!r}, '{self.currency}')"

    def __hash__(self) -> int:
        return hash((self.amount, self.currency))

    def __eq__(self, other) -> bool:
        if isinstance(other, Money):
            if self.currency != other.currency:
                raise ValueError(f"货币类型不同: {self.currency} vs {other.currency}")
            return self.amount == other.amount
        return False

    def __lt__(self, other) -> bool:
        if isinstance(other, Money):
            if self.currency != other.currency:
                raise ValueError(f"货币类型不同: {self.currency} vs {other.currency}")
            return self.amount < other.amount
        return NotImplemented

    def __le__(self, other) -> bool:
        return self == other or self < other

    def __gt__(self, other) -> bool:
        if isinstance(other, Money):
            if self.currency != other.currency:
                raise ValueError(f"货币类型不同: {self.currency} vs {other.currency}")
            return self.amount > other.amount
        return NotImplemented

    def __ge__(self, other) -> bool:
        return self == other or self > other

    def __add__(self, other) -> "Money":
        if isinstance(other, Money):
            if self.currency != other.currency:
                raise ValueError(f"货币类型不同: {self.currency} vs {other.currency}")
            return Money(self.amount + other.amount, self.currency)
        return NotImplemented

    def __sub__(self, other) -> "Money":
        if isinstance(other, Money):
            if self.currency != other.currency:
                raise ValueError(f"货币类型不同: {self.currency} vs {other.currency}")
            return Money(self.amount - other.amount, self.currency)
        return NotImplemented

    def __mul__(self, multiplier: int | float) -> "Money":
        return Money(self.amount * Decimal(str(multiplier)), self.currency)

    def __rmul__(self, multiplier: int | float) -> "Money":
        return self.__mul__(multiplier)

    def __truediv__(self, divisor: int | float) -> "Money":
        return Money(self.amount / Decimal(str(divisor)), self.currency)

    @property
    def is_positive(self) -> bool:
        """是否为正数"""
        return self.amount > 0

    @property
    def is_negative(self) -> bool:
        """是否为负数"""
        return self.amount < 0

    @property
    def is_zero(self) -> bool:
        """是否为零"""
        return self.amount == 0

    def abs(self) -> "Money":
        """返回绝对值"""
        return Money(abs(self.amount), self.currency)

    def to_yuan(self) -> Decimal:
        """转换为元（保留2位小数）"""
        return self.amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def to_wan(self) -> Decimal:
        """转换为万元"""
        return (self.amount / Decimal("10000")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    @classmethod
    def from_yuan(cls, yuan: int | float | str) -> "Money":
        """从元创建金额"""
        return cls(Decimal(str(yuan)), "CNY")

    @classmethod
    def from_wan(cls, wan: int | float | str) -> "Money":
        """从万元创建金额"""
        return cls(Decimal(str(wan)) * Decimal("10000"), "CNY")
