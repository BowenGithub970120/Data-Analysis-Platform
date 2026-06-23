"""共享回测参数值对象

提供量化和回测相关的标准化参数定义，支持跨模块共享。
"""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any


class MarketType(Enum):
    """市场类型"""

    STOCK = "stock"  # 股票
    FUTURE = "future"  # 期货
    OPTION = "option"  # 期权
    CRYPTO = "crypto"  # 加密货币


class CommissionType(Enum):
    """手续费类型"""

    PERCENT = "percent"  # 按比例（万分之...）
    PER_SHARE = "per_share"  # 按手数


class BacktestParameterProfile(Enum):
    """回测参数预设配置"""

    CONSERVATIVE = "conservative"  # 保守型（低杠杆，低仓位）
    BALANCED = "balanced"  # 平衡型（中等设置）
    AGGRESSIVE = "aggressive"  # 激进型（高杠杆，高仓位）


@dataclass(frozen=True)
class BacktestParameters:
    """
    共享回测参数

    提供标准化的回测配置，所有量化模块共享此参数定义。
    可通过 preset() 工厂方法快速创建预设配置。

    Example:
        >>> params = BacktestParameters.preset(BacktestParameterProfile.BALANCED)
        >>> print(params.initial_capital)
        1000000.0
    """

    # === 资金参数 ===
    initial_capital: float = 1_000_000.0  # 初始资金
    currency: str = "CNY"  # 货币

    # === 日期范围 ===
    start_date: date = field(default_factory=lambda: date(2023, 1, 1))
    end_date: date = field(default_factory=lambda: date(2024, 12, 31))

    # === 手续费参数 ===
    commission_type: CommissionType = CommissionType.PERCENT
    commission_rate: float = 0.0003  # 佣金费率（默认万分之3）
    stamp_tax: float = 0.001  # 印花税（默认千分之1，卖出时收取）

    # === 滑点参数 ===
    slippage_type: str = "percent"  # slippage 类型：percent / absolute
    slippage_rate: float = 0.001  # 滑点比例（默认千分之1）
    slippage_absolute: float = 0.0  # 绝对滑点（分）

    # === 仓位参数 ===
    max_position: float = 0.2  # 单只股票最大持仓比例
    max_positions: int = 10  # 最大持仓股票数量
    min_position: float = 0.01  # 最小买入比例（低于此值不买入）

    # === 风控参数 ===
    stop_loss: float = -0.05  # 止损线（默认 -5%）
    take_profit: float = 0.15  # 止盈线（默认 +15%）
    max_drawdown_limit: float = -0.2  # 最大回撤限制

    # === 市场参数 ===
    market_type: MarketType = MarketType.STOCK

    # === 数据参数 ===
    benchmark: str = "000300.SH"  # 基准指数（沪深300）
    benchmark_name: str = "沪深300"  # 基准名称
    adjust: str = "hfq"  # 复权方式：hfq=后复权，qfq=前复权，none=不复权

    # === 其他参数 ===
    heat_map: bool = False  # 是否生成热力图
    use_cache: bool = True  # 是否使用缓存

    def __post_init__(self):
        """验证参数合法性"""
        if self.initial_capital <= 0:
            raise ValueError("初始资金必须大于0")
        if self.start_date > self.end_date:
            raise ValueError("开始日期不能晚于结束日期")
        if not 0 <= self.commission_rate <= 1:
            raise ValueError("佣金费率必须在0-1之间")
        if not 0 <= self.slippage_rate <= 1:
            raise ValueError("滑点比例必须在0-1之间")
        if not 0 <= self.max_position <= 1:
            raise ValueError("最大持仓比例必须在0-1之间")

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "initial_capital": self.initial_capital,
            "currency": self.currency,
            "start_date": self.start_date.isoformat() if isinstance(self.start_date, date) else self.start_date,
            "end_date": self.end_date.isoformat() if isinstance(self.end_date, date) else self.end_date,
            "commission_type": self.commission_type.value,
            "commission_rate": self.commission_rate,
            "stamp_tax": self.stamp_tax,
            "slippage_type": self.slippage_type,
            "slippage_rate": self.slippage_rate,
            "slippage_absolute": self.slippage_absolute,
            "max_position": self.max_position,
            "max_positions": self.max_positions,
            "min_position": self.min_position,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "max_drawdown_limit": self.max_drawdown_limit,
            "market_type": self.market_type.value,
            "benchmark": self.benchmark,
            "benchmark_name": self.benchmark_name,
            "adjust": self.adjust,
            "heat_map": self.heat_map,
            "use_cache": self.use_cache,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BacktestParameters":
        """从字典创建"""
        # 处理日期类型
        if "start_date" in data and isinstance(data["start_date"], str):
            data = {**data, "start_date": date.fromisoformat(data["start_date"])}
        if "end_date" in data and isinstance(data["end_date"], str):
            data = {**data, "end_date": date.fromisoformat(data["end_date"])}
        # 处理枚举类型
        if "commission_type" in data and isinstance(data["commission_type"], str):
            data = {**data, "commission_type": CommissionType(data["commission_type"])}
        if "market_type" in data and isinstance(data["market_type"], str):
            data = {**data, "market_type": MarketType(data["market_type"])}
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    @classmethod
    def preset(cls, profile: BacktestParameterProfile) -> "BacktestParameters":
        """创建预设配置"""
        presets = {
            BacktestParameterProfile.CONSERVATIVE: {
                "initial_capital": 500_000.0,
                "commission_rate": 0.0002,
                "slippage_rate": 0.0005,
                "max_position": 0.1,
                "max_positions": 5,
                "stop_loss": -0.03,
                "take_profit": 0.1,
                "max_drawdown_limit": -0.15,
            },
            BacktestParameterProfile.BALANCED: {
                "initial_capital": 1_000_000.0,
                "commission_rate": 0.0003,
                "slippage_rate": 0.001,
                "max_position": 0.2,
                "max_positions": 10,
                "stop_loss": -0.05,
                "take_profit": 0.15,
                "max_drawdown_limit": -0.2,
            },
            BacktestParameterProfile.AGGRESSIVE: {
                "initial_capital": 2_000_000.0,
                "commission_rate": 0.0005,
                "slippage_rate": 0.002,
                "max_position": 0.3,
                "max_positions": 20,
                "stop_loss": -0.08,
                "take_profit": 0.25,
                "max_drawdown_limit": -0.3,
            },
        }
        return cls(**presets[profile])

    @property
    def date_range_days(self) -> int:
        """计算回测天数"""
        if isinstance(self.start_date, date) and isinstance(self.end_date, date):
            return (self.end_date - self.start_date).days
        return 0
