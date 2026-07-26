"""
backend/modules/paper_trade_engine/__init__.py — DEPRECATED (re-export shim)
============================================================================
迁移至: backend.src.apps.trading.infrastructure.paper_trade_engine

此文件仅在迁移过渡期保留，所有导入将自动转发到新位置。
待所有外部引用更新后删除此文件。
"""

import warnings

warnings.warn(
    "backend.modules.paper_trade_engine is deprecated. "
    "Use backend.src.apps.trading.infrastructure.paper_trade_engine instead.",
    DeprecationWarning,
    stacklevel=2,
)

from backend.src.apps.trading.infrastructure.paper_trade_engine.matching_engine import MatchingEngine
from backend.src.apps.trading.infrastructure.paper_trade_engine.order_manager import (
    Order,
    OrderManager,
    OrderSide,
    OrderStatus,
    OrderType,
)
from backend.src.apps.trading.infrastructure.paper_trade_engine.portfolio_manager import PortfolioManager

__all__ = [
    "MatchingEngine",
    "OrderManager",
    "Order",
    "OrderStatus",
    "OrderType",
    "OrderSide",
    "PortfolioManager",
]
