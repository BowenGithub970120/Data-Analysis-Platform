"""日期范围值对象"""

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class DateRange:
    """
    日期范围值对象

    确保开始日期不超过结束日期，提供便捷的日期操作方法。

    Example:
        >>> dr = DateRange(date(2024, 1, 1), date(2024, 12, 31))
        >>> print(dr.days)
        365
        >>> print(dr.contains(date(2024, 6, 15)))
        True
    """

    start_date: date
    end_date: date

    def __post_init__(self):
        # 类型转换
        if isinstance(self.start_date, datetime):
            object.__setattr__(self, "start_date", self.start_date.date())
        if isinstance(self.end_date, datetime):
            object.__setattr__(self, "end_date", self.end_date.date())

        # 验证
        if self.start_date > self.end_date:
            raise ValueError(f"开始日期 {self.start_date} 不能晚于结束日期 {self.end_date}")

    def __str__(self) -> str:
        return f"{self.start_date} ~ {self.end_date}"

    def __repr__(self) -> str:
        return f"DateRange({self.start_date!r}, {self.end_date!r})"

    def __hash__(self) -> int:
        return hash((self.start_date, self.end_date))

    def __eq__(self, other) -> bool:
        if isinstance(other, DateRange):
            return self.start_date == other.start_date and self.end_date == other.end_date
        return False

    @property
    def days(self) -> int:
        """计算日期范围内的天数（含首尾）"""
        return (self.end_date - self.start_date).days + 1

    @property
    def trading_days(self) -> int:
        """估算交易日数量（简化：假设每年252个交易日）"""
        years = self.days / 365
        return int(years * 252)

    def contains(self, check_date: date | datetime) -> bool:
        """检查日期是否在范围内"""
        if isinstance(check_date, datetime):
            check_date = check_date.date()
        return self.start_date <= check_date <= self.end_date

    def overlaps(self, other: "DateRange") -> bool:
        """检查两个日期范围是否重叠"""
        return self.start_date <= other.end_date and self.end_date >= other.start_date

    def intersection(self, other: "DateRange") -> "DateRange":
        """获取两个日期范围的交集"""
        if not self.overlaps(other):
            raise ValueError("两个日期范围没有交集")
        return DateRange(
            start_date=max(self.start_date, other.start_date),
            end_date=min(self.end_date, other.end_date),
        )

    def to_tuple(self) -> tuple:
        """转换为元组"""
        return (self.start_date, self.end_date)

    @classmethod
    def from_string(cls, start_str: str, end_str: str, sep: str = " ~ ") -> "DateRange":
        """从字符串创建日期范围

        Args:
            start_str: 开始日期字符串
            end_str: 结束日期字符串
            sep: 分隔符，默认 " ~ "
        """
        start = date.fromisoformat(start_str)
        end = date.fromisoformat(end_str)
        return cls(start, end)
