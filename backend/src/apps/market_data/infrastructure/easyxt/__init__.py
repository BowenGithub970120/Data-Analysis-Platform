"""
EasyXT 市场数据适配层 (DDD: market_data/infrastructure/easyxt)

从 backend/easyxt_core/ + backend/easyxt_strategies/ 迁移至 DDD 结构。
核心模块 (core): 数据 API、交易 API、Alpha 因子、EasyXT 适配器
策略模块 (strategies): 网格交易、趋势跟踪、条件单
"""

from .core import EasyXT, EasyXTClient, DataAPI
from .strategies import BaseStrategy, StrategySignal, StrategyStatus

__all__ = [
    "EasyXT",
    "EasyXTClient",
    "DataAPI",
    "BaseStrategy",
    "StrategySignal",
    "StrategyStatus",
]
