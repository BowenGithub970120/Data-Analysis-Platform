"""策略研究上下文 - 值对象"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class StockCode:
    """
    股票代码值对象

    验证股票代码格式，确保数据完整性。
    """

    code: str

    def __post_init__(self):
        if not self.code:
            raise ValueError("股票代码不能为空")

        # 验证格式: 6位数字
        if not self.code.isdigit() or len(self.code) != 6:
            raise ValueError(f"无效的股票代码格式: {self.code}")

    def __str__(self) -> str:
        return self.code

    @property
    def exchange(self) -> str:
        """获取交易所代码"""
        prefix = self.code[0]
        if prefix in ["0", "1", "2", "3"]:
            return "SZ"  # 深圳
        elif prefix in ["5", "6", "7", "8", "9"]:
            return "SH"  # 上海
        return "UNKNOWN"


@dataclass(frozen=True)
class DateRange:
    """
    日期范围值对象

    确保开始日期不超过结束日期。
    """

    start_date: date
    end_date: date

    def __post_init__(self):
        if self.start_date > self.end_date:
            raise ValueError(f"开始日期 {self.start_date} 不能晚于结束日期 {self.end_date}")

    @property
    def days(self) -> int:
        """计算日期范围内的天数"""
        return (self.end_date - self.start_date).days

    def contains(self, check_date: date) -> bool:
        """检查日期是否在范围内"""
        return self.start_date <= check_date <= self.end_date


@dataclass(frozen=True)
class StrategyConfig:
    """
    策略配置值对象

    Immutable configuration for strategy parameters.
    """

    initial_capital: float = 1000000.0  # 初始资金
    commission_rate: float = 0.0003  # 佣金费率
    slippage: float = 0.001  # 滑点
    max_position: float = 0.2  # 最大持仓比例

    def __post_init__(self):
        if self.initial_capital <= 0:
            raise ValueError("初始资金必须大于0")
        if not 0 <= self.commission_rate <= 1:
            raise ValueError("佣金费率必须在0-1之间")
        if not 0 <= self.slippage <= 1:
            raise ValueError("滑点必须在0-1之间")
        if not 0 <= self.max_position <= 1:
            raise ValueError("最大持仓比例必须在0-1之间")
