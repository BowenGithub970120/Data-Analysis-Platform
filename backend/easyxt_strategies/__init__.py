"""
EasyXT 实盘策略模块
===================
提供实盘可用的交易策略实现。

包含：
- base: 策略基类和信号定义
- grid_trading: 网格交易策略
- conditional_order: 条件单管理
- trend_following: 趋势跟随策略（双均线/布林带）
- adapters: 第三方策略迁移适配器
"""

from backend.easyxt_strategies.base import BaseStrategy, StrategySignal, StrategyStatus

# 导入条件单管理
from backend.easyxt_strategies.conditional_order import ConditionalOrderManager

# 导入网格交易策略
from backend.easyxt_strategies.grid_trading import GridTradingStrategy

# 导入趋势跟随策略
from backend.easyxt_strategies.trend_following import (
    BollingerBandsStrategy,
    DualMAStrategy,
    TrendLineStrategy,
)

__all__ = [
    # 基础类
    "BaseStrategy",
    "StrategyStatus",
    "StrategySignal",
    # 网格交易
    "GridTradingStrategy",
    # 条件单
    "ConditionalOrderManager",
    # 趋势跟随
    "DualMAStrategy",
    "BollingerBandsStrategy",
    "TrendLineStrategy",
]
