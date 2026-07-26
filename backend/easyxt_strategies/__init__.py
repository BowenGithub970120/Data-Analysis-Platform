"""
EasyXT 策略模块 (已迁移至 DDD: market_data/infrastructure/easyxt/strategies)

本文件为向后兼容 shim，所有导入自动重定向到新位置。
"""

import warnings

warnings.warn(
    "backend.easyxt_strategies 已迁移至 backend.src.apps.market_data.infrastructure.easyxt.strategies，"
    "请更新导入路径。旧路径将在未来版本中移除。",
    DeprecationWarning,
    stacklevel=2,
)

from backend.src.apps.market_data.infrastructure.easyxt.strategies.base import (
    BaseStrategy,
    StrategySignal,
    StrategyStatus,
)
from backend.src.apps.market_data.infrastructure.easyxt.strategies.conditional_order import ConditionalOrderManager
from backend.src.apps.market_data.infrastructure.easyxt.strategies.grid_trading import GridTradingStrategy
from backend.src.apps.market_data.infrastructure.easyxt.strategies.trend_following import (
    BollingerBandsStrategy,
    DualMAStrategy,
    TrendLineStrategy,
)

__all__ = [
    "BaseStrategy",
    "StrategyStatus",
    "StrategySignal",
    "GridTradingStrategy",
    "ConditionalOrderManager",
    "DualMAStrategy",
    "BollingerBandsStrategy",
    "TrendLineStrategy",
]
