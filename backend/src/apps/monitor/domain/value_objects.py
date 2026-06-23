"""监控上下文 - 值对象"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class Threshold:
    """
    阈值对象

    封装监控阈值，支持比较操作。
    """

    value: Decimal
    operator: str = "gt"  # gt / gte / lt / lte / eq / neq

    def __post_init__(self):
        try:
            if isinstance(self.value, int | float | str):
                object.__setattr__(self, "value", Decimal(str(self.value)))
        except (InvalidOperation, TypeError):
            raise ValueError(f"无效的阈值: {self.value}") from None  # noqa: B904
        valid_operators = {"gt", "gte", "lt", "lte", "eq", "neq"}
        if self.operator not in valid_operators:
            raise ValueError(f"无效的比较运算符: {self.operator}，必须是 {valid_operators} 之一") from None  # noqa: B904

    def __str__(self) -> str:
        op_map = {"gt": ">", "gte": ">=", "lt": "<", "lte": "<=", "eq": "=", "neq": "!="}
        return f"{op_map.get(self.operator, self.operator)} {self.value}"

    def __repr__(self) -> str:
        return f"Threshold(value={self.value!r}, operator={self.operator!r})"

    def matches(self, metric_value: float) -> bool:
        """检查指标值是否超过阈值"""
        v = float(self.value)
        if self.operator == "gt":
            return metric_value > v
        elif self.operator == "gte":
            return metric_value >= v
        elif self.operator == "lt":
            return metric_value < v
        elif self.operator == "lte":
            return metric_value <= v
        elif self.operator == "eq":
            return abs(metric_value - v) < 1e-7
        elif self.operator == "neq":
            return abs(metric_value - v) >= 1e-9
        return False

    def to_float(self) -> float:
        return float(self.value)

    @classmethod
    def greater_than(cls, value) -> "Threshold":
        return cls(Decimal(str(value)), "gt")

    @classmethod
    def less_than(cls, value) -> "Threshold":
        return cls(Decimal(str(value)), "lt")


@dataclass(frozen=True)
class MetricValue:
    """
    指标值对象

    封装监控指标值，支持单位转换。
    """

    value: Decimal
    unit: str = ""

    def __post_init__(self):
        try:
            if isinstance(self.value, int | float | str):
                object.__setattr__(self, "value", Decimal(str(self.value)))
        except (InvalidOperation, TypeError):
            raise ValueError(f"无效的指标值: {self.value}") from None  # noqa: B904

    def __str__(self) -> str:
        if self.unit:
            return f"{self.value:.4f} {self.unit}"
        return f"{self.value:.4f}"

    def __repr__(self) -> str:
        return f"MetricValue(value={self.value!r}, unit={self.unit!r})"

    def __eq__(self, other) -> bool:
        if isinstance(other, MetricValue):
            return self.value == other.value and self.unit == other.unit
        return NotImplemented

    def __lt__(self, other) -> bool:
        if isinstance(other, MetricValue) and self.unit == other.unit:
            return self.value < other.value
        return NotImplemented

    def to_float(self) -> float:
        return float(self.value)

    def convert_unit(self, new_unit: str, factor: float) -> "MetricValue":
        """单位转换"""
        new_value = self.value * Decimal(str(factor))
        return MetricValue(new_value, new_unit)

    @classmethod
    def from_float(cls, value: float, unit: str = "") -> "MetricValue":
        return cls(Decimal(str(value)), unit)
