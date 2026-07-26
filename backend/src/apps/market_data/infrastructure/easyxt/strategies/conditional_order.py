"""
条件单管理器
============
管理实盘中的止损、止盈、追踪止损等条件单。

提供便捷的条件单设置接口，与 AdvancedTradeAPI 配合使用。

Examples:
    from backend.src.apps.market_data.infrastructure.easyxt.strategies.conditional_order import ConditionalOrderManager
    from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

    api = AdvancedTradeAPI(account_id="your_id")
    api.connect()

    manager = ConditionalOrderManager(api)

    # 设置止损单
    manager.set_stop_loss("000001.SZ", trigger_price=10.0, volume=1000)

    # 设置止盈单
    manager.set_stop_profit("000001.SZ", trigger_price=15.0, volume=1000)

    # 设置追踪止损
    manager.set_trailing_stop("000001.SZ", trigger_price=12.0, volume=1000, trailing_pct=0.05)

    # 查看所有条件单
    orders = manager.get_all_orders()
"""

import logging
from typing import Any

from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI, ConditionOrder

logger = logging.getLogger(__name__)


class ConditionalOrderManager:
    """
    条件单管理器。

    简化条件单的创建、查询、取消操作。
    """

    def __init__(self, trade_api: AdvancedTradeAPI):
        """
        Args:
            trade_api: AdvancedTradeAPI 实例
        """
        self._api = trade_api
        self._orders: dict[str, ConditionOrder] = {}  # condition_id -> ConditionOrder

    def set_stop_loss(
        self,
        symbol: str,
        trigger_price: float,
        volume: int,
        remark: str = "",
    ) -> str | None:
        """
        设置止损单。

        当价格跌破 trigger_price 时，触发市价卖出。

        Args:
            symbol:        股票代码
            trigger_price: 触发价格
            volume:        卖出数量
            remark:        备注

        Returns:
            条件单 ID，失败返回 None
        """
        cond_id = self._api.set_stop_loss(symbol, trigger_price, volume, remark)
        if cond_id:
            logger.info("[条件单] 设置止损: %s @ %.4f, volume=%d", symbol, trigger_price, volume)
        return cond_id

    def set_stop_profit(
        self,
        symbol: str,
        trigger_price: float,
        volume: int,
        remark: str = "",
    ) -> str | None:
        """
        设置止盈单。

        当价格涨超 trigger_price 时，触发市价卖出。

        Args:
            symbol:        股票代码
            trigger_price: 触发价格
            volume:        卖出数量
            remark:        备注
        """
        cond_id = self._api.set_stop_profit(symbol, trigger_price, volume, remark)
        if cond_id:
            logger.info("[条件单] 设置止盈: %s @ %.4f, volume=%d", symbol, trigger_price, volume)
        return cond_id

    def set_trailing_stop(
        self,
        symbol: str,
        trigger_price: float,
        volume: int,
        trailing_pct: float = 0.05,
        remark: str = "",
    ) -> str | None:
        """
        设置追踪止损单。

        当价格从最高点下跌超过 trailing_pct 时，触发卖出。

        Args:
            symbol:        股票代码
            trigger_price: 初始触发价格（入场价附近）
            volume:        卖出数量
            trailing_pct:  追踪止损百分比（默认 5%）
            remark:        备注
        """
        cond_id = self._api.set_trailing_stop(symbol, trigger_price, volume, trailing_pct, remark)
        if cond_id:
            logger.info(
                "[条件单] 设置追踪止损: %s @ %.4f, 回调%.2f%%, volume=%d",
                symbol,
                trigger_price,
                trailing_pct * 100,
                volume,
            )
        return cond_id

    def set_price_trigger(
        self,
        symbol: str,
        trigger_price: float,
        volume: int,
        direction: str = "up",  # "up" | "down"
        side: str = "BUY",
        remark: str = "",
    ) -> str | None:
        """
        设置价格触发单。

        当价格达到指定价格时触发。

        Args:
            symbol:        股票代码
            trigger_price: 触发价格
            volume:        交易数量
            direction:     触发方向 "up"(价格上涨到) | "down"(价格下跌到)
            side:          触发后下单方向 "BUY" | "SELL"
            remark:        备注
        """
        cond_type = "price_up" if direction == "up" else "price_down"
        ConditionOrder(
            symbol=symbol,
            condition_type=cond_type,
            trigger_price=trigger_price,
            volume=volume,
            side=side,
            remark=remark,
        )

        cond_id = self._api.advanced.set_condition_order(
            symbol=symbol,
            condition_type=cond_type,
            trigger_price=trigger_price,
            volume=volume,
            side=side,
            remark=remark,
        )
        if cond_id:
            logger.info("[条件单] 设置价格触发: %s %s @ %.4f (方向: %s)", side, symbol, trigger_price, direction)
        return cond_id

    def cancel(self, condition_id: str) -> bool:
        """
        取消条件单。

        Args:
            condition_id: 条件单 ID

        Returns:
            是否成功取消
        """
        success = self._api.cancel_condition_order(condition_id)
        if success:
            logger.info("[条件单] 已取消: %s", condition_id)
        return success

    def cancel_all(self, symbol: str | None = None):
        """
        取消所有条件单。

        Args:
            symbol: 如果指定，只取消该标的的条件单
        """
        orders = self._api.get_condition_orders(symbol)
        for order in orders:
            if order.get("status") == "pending":
                self.cancel(order.get("order_id") or "")

    def get_all_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        """
        获取条件单列表。

        Args:
            symbol: 如果指定，只返回该标的的条件单

        Returns:
            条件单列表
        """
        return self._api.get_condition_orders(symbol)

    def get_pending_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        """获取待触发条件单"""
        all_orders = self.get_all_orders(symbol)
        return [o for o in all_orders if o.get("status") == "pending"]

    def get_triggered_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        """获取已触发条件单"""
        all_orders = self.get_all_orders(symbol)
        return [o for o in all_orders if o.get("status") == "triggered"]

    def get_summary(self) -> dict[str, Any]:
        """获取条件单汇总信息"""
        all_orders = self.get_all_orders()
        pending = [o for o in all_orders if o.get("status") == "pending"]
        triggered = [o for o in all_orders if o.get("status") == "triggered"]
        cancelled = [o for o in all_orders if o.get("status") == "cancelled"]

        return {
            "total": len(all_orders),
            "pending": len(pending),
            "triggered": len(triggered),
            "cancelled": len(cancelled),
            "pending_orders": pending,
        }
