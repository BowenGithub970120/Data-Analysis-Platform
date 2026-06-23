"""回测交易上下文 - 值对象"""

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class Percent:
    """
    百分比值对象

    存储和计算百分比值，避免精度问题。

    Example:
        >>> p = Percent(0.15)
        >>> print(p.to_percent())
        15.00%
        >>> print(p.to_bps())
        1500 bps
    """

    value: Decimal  # 小数形式，如 0.15 表示 15%

    def __post_init__(self):
        if isinstance(self.value, int | float):
            object.__setattr__(self, "value", Decimal(str(self.value)))

    def __str__(self) -> str:
        return f"{self.to_percent_string()}"

    def __repr__(self) -> str:
        return f"Percent({self.value!r})"

    def __hash__(self) -> int:
        return hash(self.value)

    def __eq__(self, other) -> bool:
        if isinstance(other, Percent):
            return self.value == other.value
        return False

    def __lt__(self, other) -> bool:
        if isinstance(other, Percent):
            return self.value < other.value
        return NotImplemented

    def __le__(self, other) -> bool:
        return self == other or self < other

    def __gt__(self, other) -> bool:
        if isinstance(other, Percent):
            return self.value > other.value
        return NotImplemented

    def __ge__(self, other) -> bool:
        return self == other or self > other

    def __add__(self, other) -> "Percent":
        if isinstance(other, Percent):
            return Percent(self.value + other.value)
        elif isinstance(other, int | float):
            return Percent(self.value + Decimal(str(other)))
        return NotImplemented

    def __sub__(self, other) -> "Percent":
        if isinstance(other, Percent):
            return Percent(self.value - other.value)
        elif isinstance(other, int | float):
            return Percent(self.value - Decimal(str(other)))
        return NotImplemented

    def __mul__(self, other) -> "Percent":
        if isinstance(other, int | float):
            return Percent(self.value * Decimal(str(other)))
        return NotImplemented

    def to_percent(self) -> float:
        """转换为百分比数值（如 15.0 表示 15%）"""
        return float(self.value * 100)

    def to_percent_string(self) -> str:
        """转换为百分比字符串（如 "15.00%"）"""
        return f"{self.to_percent():.2f}%"

    def to_bps(self) -> int:
        """转换为基点（basis points）"""
        return int(float(self.value) * 10000)

    def to_bps_string(self) -> str:
        """转换为基点字符串"""
        return f"{self.to_bps()} bps"

    def to_decimal(self) -> Decimal:
        """转换为小数"""
        return self.value

    @classmethod
    def from_percent(cls, percent: float) -> "Percent":
        """从百分比数值创建（如 15 表示 15%）"""
        return cls(Decimal(str(percent)) / 100)

    @classmethod
    def from_bps(cls, bps: int) -> "Percent":
        """从基点创建"""
        return cls(Decimal(str(bps)) / 10000)


@dataclass(frozen=True)
class Commission:
    """
    佣金配置值对象

    验证佣金参数合法性。
    """

    rate: Decimal = Decimal("0.0003")  # 佣金费率
    min_commission: Decimal = Decimal("5.0")  # 最低佣金
    stamp_duty: Decimal = Decimal("0.001")  # 印花税（仅卖出）

    def __post_init__(self):
        # 转换 int/float 为 Decimal
        for attr in ("rate", "min_commission", "stamp_duty"):
            value = getattr(self, attr)
            if isinstance(value, int | float):
                object.__setattr__(self, attr, Decimal(str(value)))

        # 验证非负
        for attr in ("rate", "min_commission", "stamp_duty"):
            value = getattr(self, attr)
            if value < 0:
                raise ValueError(f"{attr} 不能为负数")

    def calculate(self, amount: float, is_sell: bool = False) -> float:
        """计算佣金

        Args:
            amount: 成交金额
            is_sell: 是否为卖出

        Returns:
            float: 佣金金额
        """
        commission = float(self.rate) * amount
        commission = max(commission, float(self.min_commission))
        if is_sell:
            commission += float(self.stamp_duty) * amount
        return commission


@dataclass(frozen=True)
class BacktestConfig:
    """
    回测配置值对象

    Immutable 回测配置。
    """

    initial_capital: float = 1000000.0  # 初始资金
    commission: Commission = field(default_factory=Commission)
    slippage: float = 0.0  # 滑点
    execution_mode: str = "default"  # 执行模式
    position_size: int = 100  # 每次交易股数

    def __post_init__(self):
        if self.initial_capital <= 0:
            raise ValueError("初始资金必须大于0")
        if self.slippage < 0 or self.slippage > 1:
            raise ValueError("滑点必须在 0-1 之间")
