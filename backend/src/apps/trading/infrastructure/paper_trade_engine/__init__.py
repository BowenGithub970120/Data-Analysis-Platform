"""
backend/modules/paper_trade_engine/__init__.py
===============================================
模拟交易撮合引擎包。

对外导出：
  - MatchingEngine    - 价格/时间优先撮合引擎
  - OrderManager      - 订单生命周期管理
  - PortfolioManager  - 资金与持仓管理
"""

from .matching_engine import MatchingEngine
from .order_manager import Order, OrderManager, OrderSide, OrderStatus, OrderType
from .portfolio_manager import PortfolioManager

__all__ = [
    "MatchingEngine",
    "OrderManager",
    "Order",
    "OrderStatus",
    "OrderType",
    "OrderSide",
    "PortfolioManager",
]
