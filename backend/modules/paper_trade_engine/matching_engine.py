"""
matching_engine.py
==================
模拟撮合引擎：价格优先 + 时间优先。

支持：
  - 市价单（立即以最新价成交）
  - 限价单（价格优先：买单价格 >= 最低卖价则成交）
  - 止损单（触发后转为市价单）

撮合延迟：< 100ms（内存操作）
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timezone

from .order_manager import Order, OrderManager, OrderSide, OrderType
from .portfolio_manager import PortfolioManager

logger = logging.getLogger(__name__)


class MatchingEngine:
    """
    模拟撮合引擎。

    工作流程：
    1. 接受新订单 → 提交给 OrderManager
    2. 根据当前市场价格尝试撮合（tick-by-tick 或请求驱动）
    3. 成交后通知 PortfolioManager 更新仓位

    在 paper trading 场景中，我们不维护真实的 order book，
    而是通过「当前最新价」模拟撮合：
      - 市价单：立即以 current_price 成交（加 0.1% 滑点）
      - 限价买单：current_price <= limit_price 时成交
      - 限价卖单：current_price >= limit_price 时成交
      - 止损单：触发后转市价成交

    额外规则：
      - 中国 A 股默认启用 10% 涨跌停约束；无法成交时订单保持挂起
      - 默认手续费率 0.1%，最小手续费 5 元
    """

    SLIPPAGE_RATE = 0.001  # 市价单默认滑点 0.1%
    COMMISSION_RATE = 0.001  # 默认手续费率 0.1%
    MIN_COMMISSION = 5.0
    DEFAULT_PRICE_LIMIT_RATIO = 0.10

    def __init__(self, order_manager: OrderManager, portfolio_manager: PortfolioManager):
        self._order_mgr = order_manager
        self._portfolio_mgr = portfolio_manager
        self._current_prices: dict[str, float] = {}  # 最新行情
        self._fill_callbacks: list[Callable] = []

    def on_fill(self, callback: Callable):
        """注册成交回调（用于 WebSocket/SSE 推送）"""
        self._fill_callbacks.append(callback)

    @staticmethod
    def _is_a_share_symbol(symbol: str) -> bool:
        text = str(symbol or "").upper()
        return text.endswith((".SH", ".SZ"))

    def _estimate_prev_close(self, order: Order, current_price: float) -> float | None:
        candidates = [self._current_prices.get(order.symbol)]
        if order.price is not None and order.price > 0:
            candidates.append(float(order.price))
        if order.stop_price is not None and order.stop_price > 0:
            candidates.append(float(order.stop_price))
        for candidate in candidates:
            if candidate and candidate > 0:
                return float(candidate)
        return float(current_price) if current_price > 0 else None

    def _is_price_limit_blocked(self, order: Order, current_price: float, fill_price: float) -> bool:
        if not self._is_a_share_symbol(order.symbol):
            return False
        prev_close = self._estimate_prev_close(order, current_price)
        if not prev_close or prev_close <= 0:
            return False
        upper_limit = prev_close * (1 + self.DEFAULT_PRICE_LIMIT_RATIO)
        lower_limit = prev_close * (1 - self.DEFAULT_PRICE_LIMIT_RATIO)
        if order.side == OrderSide.BUY:
            return current_price >= upper_limit or fill_price >= upper_limit
        return current_price <= lower_limit or fill_price <= lower_limit

    def _calculate_commission(self, fill_qty: float, fill_price: float) -> float:
        gross = fill_qty * fill_price * self.COMMISSION_RATE
        if gross <= 0:
            return 0.0
        return max(self.MIN_COMMISSION, gross)

    def update_prices(self, price_map: dict[str, float]):
        """更新行情，并尝试撮合所有挂单"""
        self._current_prices.update(price_map)
        self._portfolio_mgr.update_prices(price_map)
        self._match_all_pending(list(price_map.keys()))

    def submit_order(
        self,
        account_id: str,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None = None,
        stop_price: float | None = None,
        current_price: float | None = None,
    ) -> Order:
        """
        提交新订单，并立即尝试撮合。

        返回 Order 对象（含最终状态）。
        """
        order_side = OrderSide(side)
        order_type_enum = OrderType(order_type)

        # 基本校验
        if order_type_enum == OrderType.LIMIT and price is None:
            raise ValueError("限价单必须指定 price")
        if order_type_enum == OrderType.STOP and stop_price is None:
            raise ValueError("止损单必须指定 stop_price")

        order = self._order_mgr.create_order(
            account_id=account_id,
            symbol=symbol,
            side=order_side,
            order_type=order_type_enum,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )

        reference_price = current_price if current_price is not None else self._current_prices.get(symbol)
        if reference_price and reference_price > 0:
            self._current_prices[symbol] = reference_price
            self._portfolio_mgr.update_prices({symbol: reference_price})
            self._try_match(order, reference_price)

        return order

    def _match_all_pending(self, symbols: list[str]):
        """对所有活跃挂单（指定标的）尝试撮合"""
        for account_id in self._get_all_account_ids():
            pending = self._order_mgr.list_orders(account_id)
            for order in pending:
                if not order.is_active:
                    continue
                if order.symbol not in symbols:
                    continue
                current_price = self._current_prices.get(order.symbol)
                if current_price:
                    self._try_match(order, current_price)

    def _get_all_account_ids(self) -> list[str]:
        """从当前 portfolio_manager 获取账户 ID"""
        return [self._portfolio_mgr.account_id]

    def _try_match(self, order: Order, current_price: float):
        """核心撮合逻辑"""
        if not order.is_active:
            return

        fill_price: float | None = None

        if order.order_type == OrderType.MARKET:
            # 市价单：加滑点
            if order.side == OrderSide.BUY:
                fill_price = current_price * (1 + self.SLIPPAGE_RATE)
            else:
                fill_price = current_price * (1 - self.SLIPPAGE_RATE)

        elif order.order_type == OrderType.LIMIT:
            # 限价单：价格优先
            if order.side == OrderSide.BUY and current_price <= (order.price or 0):
                fill_price = min(current_price, order.price)
            elif order.side == OrderSide.SELL and current_price >= (order.price or float("inf")):
                fill_price = max(current_price, order.price)

        elif order.order_type == OrderType.STOP:
            # 止损单：触发后转市价
            if order.side == OrderSide.SELL and current_price <= (order.stop_price or 0):
                fill_price = current_price * (1 - self.SLIPPAGE_RATE)
            elif order.side == OrderSide.BUY and current_price >= (order.stop_price or float("inf")):
                fill_price = current_price * (1 + self.SLIPPAGE_RATE)

        if fill_price is None:
            return

        if self._is_price_limit_blocked(order, current_price, fill_price):
            logger.info("订单 %s 因涨跌停限制暂未成交", order.id)
            return

        # 计算手续费
        fill_qty = order.remaining_qty
        commission = self._calculate_commission(fill_qty, fill_price)

        # 风险校验：资金是否充足
        try:
            fill_result = self._portfolio_mgr.process_fill(
                symbol=order.symbol,
                side=order.side.value,
                qty=fill_qty,
                price=fill_price,
                commission=commission,
            )
        except ValueError as e:
            self._order_mgr.reject_order(order.id, str(e))
            logger.warning(f"订单 {order.id} 被拒绝: {e}")
            return

        # 更新订单状态
        self._order_mgr.fill_order(order.id, fill_qty, fill_price, commission)

        # 通知回调
        fill_event = {
            "type": "fill",
            "order_id": order.id,
            "symbol": order.symbol,
            "side": order.side.value,
            "fill_qty": fill_qty,
            "fill_price": round(fill_price, 4),
            "commission": round(commission, 4),
            "realized_pnl": fill_result.get("realized_pnl", 0),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if hasattr(order, "realized_pnl"):
            try:
                order.realized_pnl = float(fill_result.get("realized_pnl", 0) or 0)
            except (TypeError, ValueError):
                order.realized_pnl = 0.0
        for cb in self._fill_callbacks:
            try:
                cb(fill_event)
            except Exception as e:
                logger.error(f"Fill callback error: {e}")
